#!/bin/bash
# install_phase1.sh -- ONE command on a partner's fresh Ubuntu 24.04 VPS, run as root.
# Written after a deployment done by hand, for hours, by pasting commands to a person. Every trap
# met that day is handled here instead of being explained to a human:
#   - commands pasted in the wrong window      -> one command, run once, as root
#   - password login cut before a key worked   -> passwords are cut ONLY if the partner's key is present
#   - cloud-init re-enabling passwords         -> our drop-in is 10-*.conf (first value wins)
#   - "do-release-upgrade" temptation          -> never; 24.04 only, checked first
#   - python missing for hooks                 -> python-is-python3
#   - deploy key added to the wrong repository -> the script tests the exact repository and says which
#                                                 repository the key opens instead
# It never asks for, prints or stores a password, token or private key. The partner types the
# password of their admin account ONCE (sudo needs it); everything else is automatic.
#
# Usage (as root):
#   bash install_phase1.sh --params partner.json            install (idempotent) + checks
#   bash install_phase1.sh --params partner.json --check    checks only, changes nothing
# or with environment variables instead of the file:
#   PARTNER_USER=example PARTNER_KEY="ssh-ed25519 <key> pc" SETUP_KEY="ssh-ed25519 <key> setup" \
#   TZ_PARTNER=Europe/Brussels GH_REPO=Example-Org/example-system EXCHANGE_REPO=Owner-Org/example-exchange \
#   bash install_phase1.sh
# partner.json keys used: vps.user, timezone, system_repo, exchange_repo, partner_key_pub, setup_key_pub.
# Exit code: 0 = GREEN, 1 = RED (the reason is printed), 2 = wrong system (nothing changed).
set -u
if [ "${1:-}" = --params ] && [ -f "${2:-}" ]; then
  eval "$(python3 - "$2" <<'PY'
import json, shlex, sys
d = json.load(open(sys.argv[1], encoding="utf-8"))
v = d.get("vps") or {}
pairs = {"PARTNER_USER": v.get("user") or "", "PARTNER_KEY": d.get("partner_key_pub") or "",
         "SETUP_KEY": d.get("setup_key_pub") or "", "TZ_PARTNER": d.get("timezone") or "",
         "GH_REPO": d.get("system_repo") or "", "EXCHANGE_REPO": d.get("exchange_repo") or ""}
for k, val in pairs.items():
    if val:
        print("export %s=%s" % (k, shlex.quote(val)))
PY
)"
  shift 2
fi
U="${PARTNER_USER:-}"; PK="${PARTNER_KEY:-}"; SK="${SETUP_KEY:-}"
TZP="${TZ_PARTNER:-Europe/Brussels}"; REPO="${GH_REPO:-}"; XREPO="${EXCHANGE_REPO:-}"
GH_FP="SHA256:+DiY3wvvV6TuJJhbpZisF/zLDA0zPMSvHdkr4UvCOqU"   # GitHub's published ed25519 host key
ROUGE=0
ok()   { printf '  [GREEN] %s\n' "$*"; }
ko()   { printf '  [RED]   %s\n' "$*"; ROUGE=1; }
info() { printf '  ...     %s\n' "$*"; }

[ "$(id -u)" = 0 ] || { echo "Run as root (sudo -i first)."; exit 2; }
. /etc/os-release
[ "${ID:-}" = ubuntu ] && [ "${VERSION_ID:-}" = 24.04 ] || { echo "STOP: this is ${PRETTY_NAME:-unknown}, not Ubuntu 24.04. Nothing was changed."; exit 2; }
[ -n "$U" ] || { echo "STOP: PARTNER_USER (vps.user) is empty. Nothing was changed."; exit 2; }
H="/home/$U"

# One deploy key per repository: GitHub refuses the same key on two repositories.
# deploy_key <file> <ssh alias>
deploy_key() {
  local k="$H/.ssh/$1" alias="$2"
  [ -f "$k" ] || sudo -u "$U" ssh-keygen -q -t ed25519 -N "" -C "$alias from $(hostname)" -f "$k"
  if ! grep -q "^Host $alias\$" "$H/.ssh/config" 2>/dev/null; then
    printf 'Host %s\n  HostName github.com\n  User git\n  IdentityFile %s\n  IdentitiesOnly yes\n' "$alias" "$k" >> "$H/.ssh/config"
  fi
  chown "$U:$U" "$H/.ssh/config"; chmod 600 "$H/.ssh/config"
}

if [ "${1:-}" != --check ]; then
  echo "== 1. Admin account $U"
  if ! id "$U" >/dev/null 2>&1; then
    adduser --disabled-password --gecos "" "$U" >/dev/null && info "account created"
  fi
  usermod -aG sudo "$U"
  if passwd -S "$U" | awk '{exit !($2=="L" || $2=="NP")}'; then
    echo "  Choose the password of $U (used for sudo only; keep it in your password manager):"
    passwd "$U" < /dev/tty
  fi

  echo "== 2. SSH keys"
  install -d -m 700 -o "$U" -g "$U" "$H/.ssh"
  AK="$H/.ssh/authorized_keys"; touch "$AK"
  for k in "$PK" "$SK"; do [ -n "$k" ] && printf '%s\n' "$k" >> "$AK"; done
  awk 'NF && !seen[$0]++' "$AK" > "$AK.tmp" && mv "$AK.tmp" "$AK"
  chown "$U:$U" "$AK"; chmod 600 "$AK"

  echo "== 3. Hardening (passwords cut only if the partner's own key is present)"
  if [ -n "$PK" ] && grep -qF "$(echo "$PK" | awk '{print $2}')" "$AK"; then
    printf 'PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin no\n' > /etc/ssh/sshd_config.d/10-partner-hardening.conf
    if sshd -t; then systemctl reload ssh; info "password and root login closed"
    else rm -f /etc/ssh/sshd_config.d/10-partner-hardening.conf; ko "sshd config refused, hardening rolled back"; fi
  else
    ko "PARTNER_KEY missing: passwords left OPEN on purpose (otherwise the partner would be locked out)"
  fi
  ufw allow OpenSSH >/dev/null; ufw --force enable >/dev/null

  echo "== 4. Updates and base tools (2-5 min)"
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -q >/dev/null && apt-get -y -q upgrade >/dev/null
  apt-get -y -q install unattended-upgrades python-is-python3 git >/dev/null
  systemctl enable --now unattended-upgrades >/dev/null 2>&1
  timedatectl set-timezone "$TZP" 2>/dev/null || { ln -sf "/usr/share/zoneinfo/$TZP" /etc/localtime && echo "$TZP" > /etc/timezone; }

  echo "== 5. Deploy keys: the partner's own system repository, and the exchange repository"
  deploy_key id_ed25519_deploy github-partner
  [ -n "$XREPO" ] && deploy_key id_ed25519_exchange github-exchange
  KH="$H/.ssh/known_hosts"
  if ! ssh-keygen -lf "$KH" 2>/dev/null | grep -qF "$GH_FP"; then
    T=$(mktemp); timeout 30 ssh-keyscan -T 15 -t ed25519 github.com 2>/dev/null > "$T"
    if ssh-keygen -lf "$T" | grep -qF "$GH_FP"; then cat "$T" >> "$KH"; else ko "github.com host key does not match GitHub's published fingerprint: NOT trusted"; fi
    rm -f "$T"; chown "$U:$U" "$KH"
  fi
fi

echo "== Checks"
id -nG "$U" 2>/dev/null | grep -qw sudo && ok "$U is an administrator" || ko "$U is not in sudo"
[ -s "$H/.ssh/authorized_keys" ] && ok "$(grep -c . "$H/.ssh/authorized_keys") key(s) authorised for $U" || ko "no key authorised for $U"
E=$(sshd -T 2>/dev/null)
echo "$E" | grep -qx "passwordauthentication no" && ok "password login refused" || ko "password login still open"
echo "$E" | grep -qx "permitrootlogin no" && ok "root login refused" || ko "root login still open"
ufw status | grep -q "Status: active" && ok "firewall active" || ko "firewall inactive"
systemctl is-enabled unattended-upgrades >/dev/null 2>&1 && ok "automatic security updates on" || ko "automatic updates off"
TZNOW=$(timedatectl show -p Timezone --value 2>/dev/null || readlink /etc/localtime | sed "s#.*/zoneinfo/##")
[ "$TZNOW" = "$TZP" ] && ok "time zone $TZP" || ko "time zone is $TZNOW, not $TZP"
command -v python >/dev/null && ok "$(python --version 2>&1)" || ko "python missing"
OTHERS=$(getent group sudo | cut -d: -f4 | tr ',' '\n' | grep -vx "$U" | grep -v '^$' | tr '\n' ' ')
[ -n "$OTHERS" ] && info "other administrator account(s): $OTHERS(lock with: passwd -l <name>, if unused)"

# check_repo <owner/name> <ssh alias> <key file> <write needed: yes|no>
check_repo() {
  [ -n "$1" ] && [ -f "$H/.ssh/$3.pub" ] || return 0
  if sudo -u "$U" timeout 60 git ls-remote "git@$2:$1.git" >/dev/null 2>&1; then
    ok "server can reach github.com/$1 (alias $2)"
  else
    WHO=$(sudo -u "$U" timeout 30 ssh -o BatchMode=yes -o ConnectTimeout=15 -T "$2" 2>&1 | sed -n 's/^Hi \([^!]*\)!.*/\1/p')
    ko "server cannot reach github.com/$1 yet${WHO:+ (this key is attached to $WHO instead)}"
    echo "  Add this deploy key to $1 (Settings > Deploy keys > Add$([ "$4" = yes ] && echo ", tick 'Allow write access'")):"
    echo "  $(cat "$H/.ssh/$3.pub")"
    echo "  New organisations have deploy keys OFF: Organisation Settings > Deploy keys > Enabled."
  fi
}
check_repo "$REPO" github-partner id_ed25519_deploy yes
check_repo "$XREPO" github-exchange id_ed25519_exchange yes

[ "$ROUGE" = 0 ] && { echo "RESULT: GREEN"; exit 0; } || { echo "RESULT: RED (see the [RED] lines above)"; exit 1; }
