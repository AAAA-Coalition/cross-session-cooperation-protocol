#!/bin/bash
# install_phase2.sh -- PHASE 2, ONE command, run as root on the partner's VPS after phase 1.
# Phase 1 (install_phase1.sh) hardened the machine and made the deploy keys. This script turns the
# machine into a RUNNING node, then MEASURES it, and says GREEN or RED with the reason.
#
#   sudo bash install_phase2.sh --params partner.json            install (idempotent) + checks
#   sudo bash install_phase2.sh --params partner.json --check    checks only, changes nothing
# Exit code: 0 = GREEN, 1 = RED (reason printed), 2 = wrong system or parameter (nothing changed).
# On a fresh node exactly ONE line is RED: the gateway key, which only the partner types.
#
# What it does
#   1. service account <sys>-svc; folders /opt/<sys>, /etc/<sys>, /var/lib/<sys>; /etc/<sys>/node.conf.
#   2. clones the partner's own system repository (SYSTEM_URL, optional) with phase 1's deploy key,
#      and when it cannot, says which repository that key really opens.
#   3. clones the exchange repository and installs the hourly verdict publisher (publish_verdict.py,
#      shipped beside this script): ONE path committed, never `git add -A`, IPv4 addresses and
#      secret-shaped values refused, the result read back on origin/main.
#   4. prepares a LiteLLM gateway (free models first) WITHOUT any key: the key file is created empty,
#      mode 600; the partner types the key; a .path unit restarts the gateway when the file is saved.
#   5. checks: every unit really loaded (`systemctl show` says "success" for a unit that does not
#      exist; LoadState does not lie), every enabled timer has a next run, the verdict is on the
#      exchange repository's main, the gateway answers.
# It never asks for, prints or stores a password, token or key.
#
# Parameters: environment variables, or partner.json with --params (environment wins):
#   PARTNER_USER     admin account (default: vps.user, else the sudo caller)
#   SYSTEM_NAME      short lowercase name for paths and units (default: partner)
#   NODE_NAME        default: node_name, else <sys>-node-1
#   VERDICT_ID       default: conv-<node>
#   EXCHANGE_URL     default: git@github-exchange:<exchange_repo>.git
#   SYSTEM_URL       default: git@github-partner:<system_repo>.git ; "none" skips the clone
#   GATEWAY_PORT     default: gateway.port, else 4000
#   LITELLM_VERSION  default: gateway.litellm_version, else 1.94.1
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
cd /
MODE=""; PARAMS=""
while [ $# -gt 0 ]; do
  case "$1" in
    --params) PARAMS="${2:-}"; shift 2;;
    --check) MODE=--check; shift;;
    *) echo "unknown argument: $1"; exit 2;;
  esac
done
ROUGE=0
ok()   { printf '  [GREEN] %s\n' "$*"; }
ko()   { printf '  [RED]   %s\n' "$*"; ROUGE=1; }
info() { printf '  ...     %s\n' "$*"; }
stop() { echo "STOP: $*. Nothing was changed."; exit 2; }

[ "$(id -u)" = 0 ] || { echo "Run as root: sudo bash $0"; exit 2; }
. /etc/os-release
[ "${ID:-}" = ubuntu ] && [ "${VERSION_ID:-}" = 24.04 ] || stop "this is ${PRETTY_NAME:-unknown}, not Ubuntu 24.04"
[ -d /run/systemd/system ] || stop "systemd is not running on this machine"
if [ -n "$PARAMS" ]; then
  [ -f "$PARAMS" ] || stop "parameter file $PARAMS not found"
  # Values from the file only fill what the environment did not set.
  eval "$(python3 - "$PARAMS" <<'PY'
import json, shlex, sys
d = json.load(open(sys.argv[1], encoding="utf-8"))
v, g = d.get("vps") or {}, d.get("gateway") or {}
pairs = {"P_USER": v.get("user"), "P_SYS": d.get("partner"), "P_NODE": d.get("node_name"),
         "P_XREPO": d.get("exchange_repo"), "P_SREPO": d.get("system_repo"),
         "P_PORT": g.get("port"), "P_LLV": g.get("litellm_version")}
for k, val in pairs.items():
    if val:
        print("%s=%s" % (k, shlex.quote(str(val))))
PY
)" || stop "parameter file $PARAMS is not readable JSON"
fi
U="${PARTNER_USER:-${P_USER:-${SUDO_USER:-}}}"
[ -n "$U" ] && [ "$U" != root ] || stop "run it with sudo from the admin account (or set PARTNER_USER)"
id "$U" >/dev/null 2>&1 || stop "account $U does not exist (phase 1 not done?)"
H=$(getent passwd "$U" | cut -d: -f6)
SYS="${SYSTEM_NAME:-${P_SYS:-}}"
case "$SYS" in ""|*[!a-z0-9-]*) stop "SYSTEM_NAME (partner) '$SYS' must be lowercase letters, digits and dashes";; esac
[ -f "$HERE/publish_verdict.py" ] || stop "publish_verdict.py is missing beside this script ($HERE)"

ETC="/etc/$SYS"; OPT="/opt/$SYS"; VAR="/var/lib/$SYS"
SVC="$SYS-svc"
NODE="${NODE_NAME:-${P_NODE:-$SYS-node-1}}"
VID="${VERDICT_ID:-conv-$NODE}"
XURL="${EXCHANGE_URL:-}"; [ -z "$XURL" ] && [ -n "${P_XREPO:-}" ] && XURL="git@github-exchange:${P_XREPO}.git"
[ -n "$XURL" ] || stop "EXCHANGE_URL (or exchange_repo) is empty"
SURL="${SYSTEM_URL:-}"; [ -z "$SURL" ] && [ -n "${P_SREPO:-}" ] && SURL="git@github-partner:${P_SREPO}.git"
[ "$SURL" = none ] && SURL=""
XCL="$OPT/exchange"
SCL="$OPT/system"
XREL="verdicts/$VID.json"
PORT="${GATEWAY_PORT:-${P_PORT:-4000}}"
LLV="${LITELLM_VERSION:-${P_LLV:-1.94.1}}"
GW="$SYS-litellm"
KEYF="$ETC/litellm.env"
PUB="$OPT/publish_verdict.py"
case "$XREL" in verdicts/*/*|*[!A-Za-z0-9._/-]*) stop "verdict id '$VID' is not a plain file name";; esac
as_u() { runuser -u "$U" -- env HOME="$H" GIT_TERMINAL_PROMPT=0 "$@"; }
# Process output of the LAST run of a unit only (`-u` would also return systemd's own "Finished ..."
# lines, and lines of earlier runs).
jr() {
  local id; id=$(systemctl show -p InvocationID --value "$1" 2>/dev/null)
  journalctl _SYSTEMD_UNIT="$1" ${id:+_SYSTEMD_INVOCATION_ID=$id} -n "$2" --no-pager -o cat 2>/dev/null | tr '\n' ' ' | cut -c1-300
}
# Waits (at most 2 min) for the gateway to answer; sets REP=1 if it does. Stops early if the unit is down.
gateway_answers() {
  REP=0
  for i in $(seq 1 60); do
    python3 -c "import urllib.request,sys;sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:$PORT/health/liveliness',timeout=3).status==200 else 1)" 2>/dev/null && { REP=1; return; }
    systemctl is-active -q "$GW.service" || [ "$i" -lt 5 ] || return
    sleep 2
  done
}

echo "Phase 2 -- system '$SYS' on $(hostname), admin $U, node $NODE"

UNITS="$SYS-verdict.service $SYS-verdict.timer $GW.service $GW-key.path $GW-key.service"
TIMERS_ON="$SYS-verdict.timer"

if [ "$MODE" != --check ]; then
  T0=$(date +%s)
  echo "== 1. Service account, folders, node.conf"
  if ! id "$SVC" >/dev/null 2>&1; then
    useradd --system --home-dir "$VAR" --no-create-home --shell /usr/sbin/nologin "$SVC" && info "service account $SVC created"
  fi
  install -d -m 755 "$OPT" "$OPT/litellm" "$ETC"
  install -d -m 755 -o "$SVC" -g "$SVC" "$VAR" "$VAR/litellm"
  install -m 755 -o root -g root "$HERE/publish_verdict.py" "$PUB"
  if [ ! -f "$ETC/node.conf" ]; then
    printf '%s\n' "# Written once by install_phase2.sh; never overwritten." "NODE_NAME=\"$NODE\"" "NODE_HOST=\"$(hostname)\"" > "$ETC/node.conf"
    chmod 644 "$ETC/node.conf"; info "$ETC/node.conf written (node $NODE)"
  fi

  echo "== 2. The partner's system repository"
  if [ -z "$SURL" ]; then info "no system repository given (SYSTEM_URL=none): skipped"
  elif [ ! -d "$SCL/.git" ]; then
    install -d -m 755 -o "$U" -g "$U" "$SCL"
    as_u timeout 300 git clone -q "$SURL" "$SCL" 2>&1 | sed 's/^/          /'
    [ -d "$SCL/.git" ] && info "system repository cloned into $SCL"
  elif [ "$(as_u git -C "$SCL" remote get-url origin 2>/dev/null)" != "$SURL" ]; then
    as_u git -C "$SCL" remote set-url origin "$SURL" && info "system repository origin aligned on $SURL"
  fi

  echo "== 3. Exchange repository and the verdict publisher"
  if [ ! -d "$XCL/.git" ]; then
    install -d -m 755 -o "$U" -g "$U" "$XCL"
    as_u timeout 300 git clone -q "$XURL" "$XCL" 2>&1 | sed 's/^/          /' ; [ -d "$XCL/.git" ] && info "exchange repository cloned into $XCL"
  elif [ "$(as_u git -C "$XCL" remote get-url origin)" != "$XURL" ]; then
    as_u git -C "$XCL" remote set-url origin "$XURL"
  fi

  echo "== 4. Gateway (LiteLLM, free models first, no key here) -- the first install takes 2-5 min"
  if [ ! -x "$OPT/litellm/venv/bin/litellm" ]; then
    export DEBIAN_FRONTEND=noninteractive
    dpkg -s python3-venv >/dev/null 2>&1 || { apt-get update -q >/dev/null; apt-get -y -q install python3-venv >/dev/null; }
    python3 -m venv "$OPT/litellm/venv" && "$OPT/litellm/venv/bin/pip" install -q --disable-pip-version-check "litellm[proxy]==$LLV" >/dev/null 2>&1 \
      && info "LiteLLM $LLV installed" || ko "LiteLLM $LLV could not be installed in $OPT/litellm/venv"
  fi
  if [ ! -f "$ETC/litellm.yaml" ]; then
    cat > "$ETC/litellm.yaml" <<'CONFIG'
# Local gateway. FREE models first. No key in this file: it is read from litellm.env.
# "openrouter/openrouter/free" is intended: the first segment is the provider, then OpenRouter's own
# slug "openrouter/free", which picks a free model available at the time of the call.
# Free model names change often: check https://openrouter.ai/models?max_price=0 and edit this list.
model_list:
  - model_name: chat-free
    litellm_params:
      model: openrouter/openrouter/free
      api_key: os.environ/OPENROUTER_API_KEY
  - model_name: chat-free-2
    litellm_params:
      model: openrouter/google/gemma-4-31b-it:free
      api_key: os.environ/OPENROUTER_API_KEY
  - model_name: chat-free-3
    litellm_params:
      model: openrouter/nvidia/nemotron-3-super-120b-a12b:free
      api_key: os.environ/OPENROUTER_API_KEY
router_settings:
  fallbacks:
    - chat-free: ["chat-free-2", "chat-free-3"]
litellm_settings:
  drop_params: true
CONFIG
    chmod 644 "$ETC/litellm.yaml"
  fi
  if [ ! -f "$KEYF" ]; then
    printf '%s\n' "# OpenRouter key of the local gateway: type it right after the = sign, save, close." \
      "# The gateway restarts by itself when this file is saved. Never paste this key anywhere else." \
      "OPENROUTER_API_KEY=" > "$KEYF"
  fi
  chown root:root "$KEYF"; chmod 600 "$KEYF"

  echo "== 5. systemd units"
  printf '%s\n' "[Unit]" "Description=$SYS - health verdict of this node, published to the exchange repository" \
    "After=network-online.target" "Wants=network-online.target" "" "[Service]" "Type=oneshot" "User=$U" "Group=$U" \
    "Environment=VERDICT_CLONE=$XCL" "Environment=VERDICT_FILE=$XREL" "Environment=NODE_CONF=$ETC/node.conf" \
    "Environment=GATEWAY_URL=http://127.0.0.1:$PORT" \
    "Environment=\"WATCHED_UNITS=$TIMERS_ON $GW.service\"" "Environment=GIT_TERMINAL_PROMPT=0" \
    "ExecStart=/usr/bin/python3 -I $PUB" "TimeoutStartSec=300" \
    > "/etc/systemd/system/$SYS-verdict.service"
  printf '%s\n' "[Unit]" "Description=$SYS - publish the node verdict every hour" "" "[Timer]" "OnCalendar=hourly" \
    "Persistent=true" "RandomizedDelaySec=120" "Unit=$SYS-verdict.service" "" "[Install]" "WantedBy=timers.target" \
    > "/etc/systemd/system/$SYS-verdict.timer"
  printf '%s\n' "[Unit]" "Description=$SYS - LiteLLM gateway, free models first, local only" \
    "After=network-online.target" "Wants=network-online.target" "" "[Service]" "Type=simple" "User=$SVC" "Group=$SVC" \
    "WorkingDirectory=$VAR/litellm" "Environment=HOME=$VAR/litellm" "Environment=LITELLM_LOCAL_MODEL_COST_MAP=True" \
    "Environment=LITELLM_TELEMETRY=False" "EnvironmentFile=$KEYF" \
    "ExecStart=$OPT/litellm/venv/bin/litellm --config $ETC/litellm.yaml --host 127.0.0.1 --port $PORT" \
    "Restart=on-failure" "RestartSec=10" "" "[Install]" "WantedBy=multi-user.target" > "/etc/systemd/system/$GW.service"
  printf '%s\n' "[Unit]" "Description=$SYS - restart the gateway when its key file is saved" "" "[Path]" \
    "PathChanged=$KEYF" "Unit=$GW-key.service" "" "[Install]" "WantedBy=paths.target" > "/etc/systemd/system/$GW-key.path"
  printf '%s\n' "[Unit]" "Description=$SYS - restart the gateway (its key file changed)" "" "[Service]" "Type=oneshot" \
    "ExecStart=/usr/bin/systemctl restart $GW.service" > "/etc/systemd/system/$GW-key.service"
  systemctl daemon-reload
  for t in $TIMERS_ON; do systemctl enable --now "$t" >/dev/null 2>&1; done
  systemctl enable "$GW.service" "$GW-key.path" >/dev/null 2>&1
  systemctl start "$GW-key.path"
  systemctl is-active -q "$GW.service" || systemctl start "$GW.service"

  echo "== 6. First run (a measurement)"
  gateway_answers   # the verdict reports whether the gateway answers: give it its start-up time first
  timeout 900 systemctl start "$SYS-verdict.service" 2>/dev/null   # the result is read below, from the destination
fi

echo "== Checks"
if [ -f "$ETC/node.conf" ]; then
  V=$(bash -c ". '$ETC/node.conf'; echo \"\$NODE_NAME|\$NODE_HOST\"")
  [ "${V#*|}" = "$(hostname)" ] && ok "node ${V%%|*} on $(hostname) ($ETC/node.conf)" \
    || ko "$ETC/node.conf says host ${V#*|}, this machine is $(hostname)"
else ko "$ETC/node.conf missing"; fi
id "$SVC" >/dev/null 2>&1 && ok "service account $SVC exists" || ko "service account $SVC missing"
cmp -s "$HERE/publish_verdict.py" "$PUB" && ok "verdict publisher installed, identical to the kit" \
  || ko "$PUB differs from $HERE/publish_verdict.py or is missing"

if [ -n "$SURL" ]; then
  if [ ! -d "$SCL/.git" ]; then ko "system repository not cloned into $SCL ($SURL)"
  elif as_u timeout 60 git -C "$SCL" ls-remote origin >/dev/null 2>&1; then ok "system repository $SCL readable (origin $SURL)"
  else
    ko "system repository $SCL cannot read its origin $SURL"
    AL=$(echo "$SURL" | sed -n 's/^[^@/]*@\([^:]*\):.*/\1/p')
    WHO=""; [ -n "$AL" ] && WHO=$(as_u timeout 30 ssh -o BatchMode=yes -o ConnectTimeout=15 -T "$AL" 2>&1 | sed -n 's/^Hi \([^!]*\)!.*/\1/p')
    if [ -n "$WHO" ] && [ "git@$AL:$WHO.git" != "$SURL" ]; then
      echo "          the key of '$AL' opens $WHO, not $SURL."
      echo "          Either SYSTEM_URL is wrong, or the key belongs on the other repository (Settings > Deploy keys)."
    else
      echo "          add the deploy key of $U ($H/.ssh/id_ed25519_deploy.pub) to that repository, then rerun"
    fi
  fi
fi
[ -n "$SURL" ] && [ -d "$SCL/.git" ] && [ "$(as_u git -C "$SCL" remote get-url origin 2>/dev/null)" != "$SURL" ] \
  && ko "system repository origin is $(as_u git -C "$SCL" remote get-url origin), expected $SURL"

for n in $UNITS; do
  LS=$(systemctl show -p LoadState --value "$n" 2>/dev/null)
  [ "$LS" = loaded ] || ko "$n: LoadState=${LS:-?} (unit file missing or broken)"
done
NL=0; for n in $UNITS; do [ "$(systemctl show -p LoadState --value "$n")" = loaded ] && NL=$((NL+1)); done
NT=$(echo $UNITS | wc -w)
[ "$NL" = "$NT" ] && ok "$NL/$NT units loaded by systemd (LoadState=loaded)"
for t in $TIMERS_ON; do
  NEXT=$(systemctl list-timers --all --no-legend --no-pager "$t" 2>/dev/null | awk 'NR==1{print $1" "$2" "$3}')
  if systemctl is-enabled -q "$t" && systemctl is-active -q "$t" && [ -n "$NEXT" ] && [ "${NEXT%% *}" != "-" ] && [ "${NEXT%% *}" != "n/a" ]; then
    ok "$t enabled, next run $NEXT"
  else ko "$t: not enabled/active or no next run"; fi
done

# Exchange verdict: measured on the DESTINATION (origin/main), never from the push's exit code.
if [ -d "$XCL/.git" ] && as_u timeout 120 git -C "$XCL" fetch -q origin main 2>/dev/null; then
  CT=$(as_u git -C "$XCL" log -1 --format=%ct origin/main -- "$XREL" 2>/dev/null)
  if [ -z "$CT" ]; then
    ko "no $XREL on the exchange repository's main: $(jr "$SYS-verdict.service" 2)"
  else
    AGE=$(( $(date +%s) - CT )); LIM=7200; [ "$MODE" != --check ] && LIM=$(( $(date +%s) - T0 + 60 ))
    BODY=$(as_u git -C "$XCL" show "origin/main:$XREL" 2>/dev/null)
    if echo "$BODY" | grep -qE '(^|[^0-9.])([0-9]{1,3}\.){3}[0-9]{1,3}([^0-9.]|$)'; then ko "$XREL on main contains an IPv4 address"
    elif [ "$AGE" -le "$LIM" ]; then ok "$XREL on the exchange repository's main, $((AGE/60)) min old, node state: $(echo "$BODY" | python3 -c 'import json,sys;d=json.load(sys.stdin);print(d.get("state"), "; ".join(d.get("reasons") or []))' 2>/dev/null)"
    else ko "$XREL on main is $((AGE/60)) min old (stale): $(jr "$SYS-verdict.service" 2)"; fi
  fi
else ko "exchange repository $XURL not readable from $XCL (deploy key github-exchange of $U?)"; fi

# Gateway: the process must answer; the key is the partner's to type.
gateway_answers
[ "$REP" = 1 ] && ok "gateway answers on 127.0.0.1:$PORT" || ko "gateway does not answer on 127.0.0.1:$PORT: $(jr "$GW.service" 2)"
P=$(stat -c '%a %U' "$KEYF" 2>/dev/null)
[ "$P" = "600 root" ] || ko "$KEYF must be mode 600 owned by root (is: ${P:-missing})"
if grep -qE '^OPENROUTER_API_KEY=[^[:space:]]+' "$KEYF" 2>/dev/null; then
  if [ "$REP" = 1 ]; then
    HC=$(python3 - "$PORT" <<'CALL' 2>/dev/null
import json, sys, urllib.request, urllib.error
r = urllib.request.Request("http://127.0.0.1:%s/v1/chat/completions" % sys.argv[1], method="POST",
    data=json.dumps({"model": "chat-free", "max_tokens": 5, "messages": [{"role": "user", "content": "Reply OK"}]}).encode(),
    headers={"Content-Type": "application/json"})
try:
    print(urllib.request.urlopen(r, timeout=90).status)
except urllib.error.HTTPError as e:
    print(e.code)
except Exception:
    print("no answer")
CALL
)
    [ "$HC" = 200 ] && ok "OpenRouter key present (not shown); a free model answers through the gateway" \
      || ko "OpenRouter key present but a free model call fails (HTTP ${HC:-?}): check the key with: sudo nano $KEYF"
  else ko "OpenRouter key present but the gateway does not answer"; fi
else
  ko "OPENROUTER key missing: the partner types it with: sudo nano $KEYF  (the gateway restarts by itself when the file is saved)"
fi

[ "$ROUGE" = 0 ] && { echo "RESULT: GREEN"; exit 0; } || { echo "RESULT: RED (see the [RED] lines above)"; exit 1; }
