#!/bin/bash
# test_phase2.sh -- proves install_phase2.sh on a CLEAN Ubuntu 24.04 with systemd as PID 1 (privileged
# docker container), before any partner runs it. Never touches GitHub: the partner's system repository
# and the exchange repository are local bare repositories inside the container.
#
#   bash vps/test_phase2.sh            (from the repository root; needs docker, and network for pip)
#   DOCKER="docker" bash vps/test_phase2.sh     (default: "sudo docker" when not root)
# Each case states what it expects; a case that does not get it is FAIL. Exit 0 only if all pass.
# The first run installs LiteLLM from PyPI inside the container: count 3-6 minutes.
set -u
ROOT=$(cd "$(dirname "$0")/.." && pwd)
P2DIR="$ROOT/vps"; MODEL="$ROOT/exchange-template"
if [ -z "${DOCKER:-}" ]; then if [ "$(id -u)" = 0 ] || ! command -v sudo >/dev/null; then DOCKER=docker; else DOCKER="sudo docker"; fi; fi
D="$DOCKER"
IMG=phase2-systemd-test:24.04; C=phase2-test-$$
PASS=0; FAIL=0
case_() { if [ "$2" = 0 ]; then echo "PASS  $1"; PASS=$((PASS+1)); else echo "FAIL  $1"; FAIL=$((FAIL+1)); fi; }
dx() { $D exec "$C" bash -c "$1"; }
nred() { echo "$1" | grep -c '^  \[RED\]'; }   # the [RED] check lines, not "RESULT: RED (see the [RED] lines)"

B=$(mktemp -d)
printf '%s\n' "FROM ubuntu:24.04" \
  "RUN apt-get update -q && DEBIAN_FRONTEND=noninteractive apt-get install -y -q systemd systemd-sysv git python3 python-is-python3 python3-venv sudo ca-certificates openssh-client && apt-get clean" \
  "RUN systemctl mask systemd-logind.service getty.target console-getty.service" \
  "STOPSIGNAL SIGRTMIN+3" 'CMD ["/sbin/init"]' > "$B/Dockerfile"
$D build -q -t "$IMG" "$B" >/dev/null || { echo "image build failed"; exit 2; }
$D run -d --privileged --cgroupns=host -v /sys/fs/cgroup:/sys/fs/cgroup:rw --tmpfs /run --tmpfs /run/lock \
  --hostname test-node-host --name "$C" "$IMG" >/dev/null || { echo "container start failed"; exit 2; }
trap '$D rm -f "$C" >/dev/null 2>&1; rm -rf "$B"' EXIT
for i in $(seq 1 30); do dx 'systemctl is-system-running 2>/dev/null' | grep -qE 'running|degraded' && break; sleep 1; done
dx 'systemctl is-system-running' ; echo "systemd PID 1: $(dx 'cat /proc/1/comm')"

# State left by phase 1 (admin account in sudo, git, python), the kit's vps/ folder and a partner.json
# in the admin's home, and two local bare repositories standing for GitHub.
$D cp "$P2DIR" "$C:/tmp/vps"; $D cp "$MODEL" "$C:/tmp/model"; $D cp "$ROOT/partner.example.json" "$C:/tmp/partner.json"
dx 'useradd -m -s /bin/bash -G sudo example && mkdir -p /srv/git && chown example:example /srv/git'
dx 'cp -r /tmp/vps /home/example/onboarding && cp /tmp/partner.json /home/example/onboarding/partner.json && chown -R example:example /home/example/onboarding'
dx 'runuser -u example -- bash -c "mkdir /tmp/sys && cd /tmp/sys && echo system > README.md && git init -q -b main && git add -A && git -c user.name=t -c user.email=t@t commit -qm system && git init -q --bare -b main /srv/git/system.git && git push -q /srv/git/system.git main"'
dx 'runuser -u example -- bash -c "cp -r /tmp/model /tmp/ech && cd /tmp/ech && git init -q -b main && git add -A && git -c user.name=t -c user.email=t@t commit -qm model && git init -q --bare -b main /srv/git/exchange.git && git push -q /srv/git/exchange.git main"'
ECH='git --git-dir=/srv/git/exchange.git'
REL=verdicts/conv-example-node-1.json
ENVV='SUDO_USER=example EXCHANGE_URL=/srv/git/exchange.git SYSTEM_URL=/srv/git/system.git'
RUN="cd /home/example && $ENVV bash /home/example/onboarding/install_phase2.sh --params /home/example/onboarding/partner.json"

echo "== case 1: first install (expected: RED for the missing key only)"
OUT=$(dx "$RUN" 2>&1); RC=$?; echo "$OUT"
REDS=$(nred "$OUT")
case_ "exit 1 and a single RED line, the missing OpenRouter key (rc=$RC, RED=$REDS)" $([ "$RC" = 1 ] && [ "$REDS" = 1 ] && echo "$OUT" | grep '^  \[RED\]' | grep -q 'OPENROUTER key missing: the partner types it with: sudo nano /etc/example/litellm.env'; echo $?)
dx "$ECH show main:$REL"
case_ "the published verdict says GREEN (gateway alive, no failed unit)" $(dx "$ECH show main:$REL" | python3 -c 'import json,sys;d=json.load(sys.stdin);sys.exit(0 if d["state"]=="GREEN" and d["checks"]["gateway_alive"] is True else 1)'; echo $?)
case_ "the verdict is on the exchange repository's main" $(dx "$ECH cat-file -e main:$REL"; echo $?)
case_ "the verdict commit touches ONLY $REL" $([ "$(dx "$ECH log -1 --name-only --format= main")" = "$REL" ]; echo $?)
case_ "the exchange guard would accept the whole repository" $(dx "$ECH ls-tree -r --name-only main" | while read -r f; do case "$f" in README.md|.github/workflows/guard.yml|*/.gitkeep|mailboxes/*/inbox/*.md|mailboxes/*/archive/*.md|verdicts/*.json|setup/partner.json|setup/*.ps1|setup/*.py|setup/*.sh|setup/*.md) ;; *) echo "$f";; esac; done | grep -q . ; [ $? = 1 ]; echo $?)
case_ "the verdict is valid JSON, without an IPv4 address" $(dx "$ECH show main:$REL" | python3 -c 'import json,re,sys;t=sys.stdin.read();json.loads(t);sys.exit(1 if re.search(r"(?<![0-9.])(?:[0-9]{1,3}\.){3}[0-9]{1,3}(?![0-9.])",t) else 0)'; echo $?)
case_ "key file 600 root, empty fill-in line" $([ "$(dx 'stat -c "%a %U" /etc/example/litellm.env')" = "600 root" ] && dx 'grep -qx "OPENROUTER_API_KEY=" /etc/example/litellm.env'; echo $?)
case_ "node.conf: name example-node-1 (from partner.json), host = hostname" $(dx '. /etc/example/node.conf && [ "$NODE_NAME" = example-node-1 ] && [ "$NODE_HOST" = "$(hostname)" ]'; echo $?)
case_ "system repository cloned, owned by the admin account" $(dx '[ -f /opt/example/system/README.md ] && [ "$(stat -c %U /opt/example/system)" = example ]'; echo $?)
N1=$(dx "$ECH rev-list --count main")

echo "== case 2: full rerun (idempotence)"
BEFORE=$(dx 'md5sum /etc/example/node.conf /etc/example/litellm.yaml /etc/example/litellm.env')
OUT=$(dx "$RUN" 2>&1); RC=$?
case_ "same result on rerun (rc=$RC, RED=$(nred "$OUT"))" $([ "$RC" = 1 ] && [ "$(nred "$OUT")" = 1 ]; echo $?)
case_ "configuration files not overwritten" $([ "$BEFORE" = "$(dx 'md5sum /etc/example/node.conf /etc/example/litellm.yaml /etc/example/litellm.env')" ]; echo $?)
N2=$(dx "$ECH rev-list --count main")
case_ "exactly one more verdict ($N1 -> $N2)" $([ "$N2" = $((N1+1)) ]; echo $?)

echo "== case 3: --check changes nothing"
OUT=$(dx "$RUN --check" 2>&1); RC=$?
case_ "--check: rc=1, only the key in red, exchange repository unchanged" $([ "$RC" = 1 ] && [ "$(nred "$OUT")" = 1 ] && [ "$(dx "$ECH rev-list --count main")" = "$N2" ]; echo $?)

echo "== case 4: an IPv4 address in the verdict -> refused, nothing published"
dx 'cp /etc/example/node.conf /tmp/nc && sed -i "s|^NODE_HOST=.*|NODE_HOST=\"203.0.113.40\"|" /etc/example/node.conf'
dx 'systemctl start example-verdict.service 2>/dev/null'
J=$(dx 'journalctl _SYSTEMD_UNIT=example-verdict.service -n 20 --no-pager -o cat')
case_ "the publisher refuses (journal: REFUSED ... IPv4) and the repository does not move" $(echo "$J" | grep -q 'REFUSED: the verdict contains an IPv4' && [ "$(dx "$ECH rev-list --count main")" = "$N2" ]; echo $?)
dx 'cp /tmp/nc /etc/example/node.conf'

echo "== case 5: a unit file removed -> RED LoadState"
dx 'mv /etc/systemd/system/example-verdict.timer /tmp/ && systemctl daemon-reload'
OUT=$(dx "$RUN --check" 2>&1)
case_ "missing unit reported (LoadState=not-found)" $(echo "$OUT" | grep -q 'example-verdict.timer: LoadState=not-found'; echo $?)
dx 'mv /tmp/example-verdict.timer /etc/systemd/system/ && systemctl daemon-reload && systemctl enable --now example-verdict.timer 2>/dev/null'

echo "== case 6: the system repository cannot be read (the real case: deploy key on the wrong repository)"
dx 'mv /srv/git/system.git /srv/git/system-moved.git'
OUT=$(dx "$RUN --check" 2>&1)
echo "$OUT" | grep -A1 'system repository'
case_ "RED with the reason and the remedy" $(echo "$OUT" | grep -q 'cannot read its origin /srv/git/system.git' && echo "$OUT" | grep -q 'add the deploy key of example'; echo $?)
dx 'mv /srv/git/system-moved.git /srv/git/system.git'
OUT=$(dx "$RUN --check" 2>&1)
case_ "repository back -> GREEN again on that line" $(echo "$OUT" | grep -q 'GREEN\] system repository /opt/example/system readable'; echo $?)

echo "== case 7: the key is typed -> the gateway restarts by itself, the key is never shown"
AV=$(dx 'systemctl show -p InvocationID --value example-litellm.service')
dx 'printf "%s\n" "OPENROUTER_API_KEY=test-key-not-valid-0000" >> /etc/example/litellm.env'
for i in $(seq 1 30); do AP=$(dx 'systemctl show -p InvocationID --value example-litellm.service'); [ "$AP" != "$AV" ] && break; sleep 1; done
case_ "restart by the .path unit when the file is saved" $([ "$AP" != "$AV" ]; echo $?)
OUT=$(dx "$RUN --check" 2>&1); echo "$OUT" | grep -E 'gateway|OpenRouter'
case_ "wrong key: explicit RED, value never shown" $(echo "$OUT" | grep -q 'OpenRouter key present but a free model call fails' && ! echo "$OUT" | grep -q 'test-key-not-valid'; echo $?)

echo "== case 8: wrong account / no parameters -> exit 2, nothing changed"
dx 'cd / && PARTNER_USER=nobody-here EXCHANGE_URL=/srv/git/exchange.git SYSTEM_NAME=example bash /home/example/onboarding/install_phase2.sh >/dev/null 2>&1'; R=$?
case_ "account does not exist: exit 2" $([ "$R" = 2 ]; echo $?)
dx 'cd / && EXCHANGE_URL=/srv/git/exchange.git SYSTEM_NAME=example bash /home/example/onboarding/install_phase2.sh >/dev/null 2>&1'; R=$?
case_ "run without sudo and without vps.user (no SUDO_USER): exit 2" $([ "$R" = 2 ]; echo $?)
dx 'cd / && SUDO_USER=example SYSTEM_NAME=example bash /home/example/onboarding/install_phase2.sh >/dev/null 2>&1'; R=$?
case_ "no exchange repository given: exit 2" $([ "$R" = 2 ]; echo $?)

echo "== result: $PASS passed, $FAIL failed"
[ "$FAIL" = 0 ]
