#!/bin/bash
# installer_revue_fiabilite_partenaire.sh -- the weekly reliability review, as systemd timers on the partner's
# SERVER. Version 1, 29 November 2026.
#
#   sudo bash ~/installer_revue_fiabilite_partenaire.sh             install (idempotent), first run, checks
#   sudo bash ~/installer_revue_fiabilite_partenaire.sh --verifier  checks only, changes nothing
# Exit code: 0 = GREEN, 1 = RED (reason printed), 2 = wrong system / prerequisites (nothing changed).
#
# Why: the rule "every week, re-measure what you promised, what you called done, and what must run" is only
# kept if something outside the AI session asks for it. A timer inside a chat session dies with the session
# (we lost a deployment that way). So the server asks, every Monday, and checks that it did ask.
#
# What it installs (names after the system <sys>, read in /etc/<sys>/noeud.conf like the other kit scripts):
#   /usr/local/lib/<sys>-revue/revue_fiabilite.py      copied from the folder of this file (same kit)
#   <sys>-revue-fiabilite.timer    Monday 07:00 partner time (PARTNER_TZ), Persistent: one review REQUEST per
#                                  ISO week in the inbox of the server AI session (phase 3), read from
#                                  <sys>-claude-facteur.service; without a session, a file in /var/lib/<sys>/revue/.
#   <sys>-fraicheur-registres.timer  every 6 h: first the WITNESS (a planted stale register must turn RED),
#                                  then the check: RED if the weekly review was not asked for 8 days, or if a
#                                  register listed in /etc/<sys>/registres_surveilles.json has not moved for
#                                  longer than its maximum age. RED = the unit fails = your failure alerts
#                                  (<sys>-veille-echec@ of the server watch, file 20, and notify-failure@ if present).
# The register list is yours: copy registres_surveilles.example.json, keep only registers whose cadence you know.
#
# Bench only: REVUE_A_BLANC=1 writes the units into REVUE_UNITES_DIR (default: a temp folder), prints them, runs the
# witness, and calls no systemctl. PARTNER_SYS, PARTNER_TZ override what is read from /etc/<sys>/.
set -u
ICI=$(cd "$(dirname "$0")" && pwd)
MODE=install; [ "${1:-}" = --verifier ] && MODE=verifier
ABLANC="${REVUE_A_BLANC:-0}"
RED=0
red()  { echo "  [RED] $*"; RED=1; }
ok()   { echo "  [OK] $*"; }
info() { echo "  - $*"; }
stop() { echo "  [STOP] $*"; exit 2; }

if [ "$ABLANC" != 1 ]; then
  [ "$(id -u)" = 0 ] || stop "run with sudo"
  command -v systemctl >/dev/null || stop "systemctl not found: this server does not run systemd"
fi
command -v python3 >/dev/null || stop "python3 not found"

SYS="${PARTNER_SYS:-}"
if [ -z "$SYS" ]; then
  N=$(ls -1 /etc/*/noeud.conf 2>/dev/null | wc -l)
  [ "$N" = 1 ] || stop "found $N /etc/*/noeud.conf; set PARTNER_SYS"
  SYS=$(ls -1 /etc/*/noeud.conf | cut -d/ -f3)
fi
case "$SYS" in ''|*[!a-z0-9-]*) stop "system name '$SYS' is not a plain lowercase name";; esac

pconf() {   # pconf KEY -> the value from /etc/<sys>/partenaire.conf or noeud.conf (read, never sourced)
  local f v
  for f in "/etc/$SYS/partenaire.conf" "/etc/$SYS/noeud.conf"; do
    [ -r "$f" ] || continue
    v=$(sed -n "s/^$1=[\"']\{0,1\}\([^\"']*\)[\"']\{0,1\}[[:space:]]*\$/\1/p" "$f" | tail -n 1)
    [ -n "$v" ] && { printf '%s' "$v"; return 0; }
  done
  return 0
}
TZV="${PARTNER_TZ:-$(pconf PARTNER_TZ)}"
if [ -z "$TZV" ] && [ "$ABLANC" != 1 ]; then
  TZV=$(readlink /etc/localtime 2>/dev/null | sed -n 's#.*/zoneinfo/##p')
  case "$TZV" in UTC|Etc/UTC|Universal|Etc/Universal|Zulu|Etc/Zulu) TZV="" ;; esac
fi
[ -n "$TZV" ] || stop "partner time zone unknown: set PARTNER_TZ in /etc/$SYS/partenaire.conf (e.g. Asia/Kuala_Lumpur)"

LIB="/usr/local/lib/$SYS-revue"; PY="$LIB/revue_fiabilite.py"; ETAT="/var/lib/$SYS/revue"
REG="/etc/$SYS/registres_surveilles.json"
U_REV="$SYS-revue-fiabilite"; U_FR="$SYS-fraicheur-registres"
UDIR="${REVUE_UNITES_DIR:-/etc/systemd/system}"
if [ "$ABLANC" = 1 ]; then UDIR="${REVUE_UNITES_DIR:-$(mktemp -d)}"; PY="$ICI/revue_fiabilite.py"; ETAT="$UDIR/etat"; fi

echo "Weekly reliability review -- system $SYS, time zone $TZV, mode $MODE$([ "$ABLANC" = 1 ] && echo ' (bench, no systemctl)')"

# where the server AI session reads its inbox (phase 3), read from the installed unit, never guessed
CLONE=""; IDENT=""
if [ "$ABLANC" != 1 ] && [ "$(systemctl show -p LoadState --value "$SYS-claude-facteur.service" 2>/dev/null)" = loaded ]; then
  ENVL=$(systemctl show -p Environment --value "$SYS-claude-facteur.service" 2>/dev/null)
  CLONE=$(printf '%s\n' $ENVL | sed -n 's/^FACTEUR_CLONE=//p' | tail -n 1)
  IDENT=$(printf '%s\n' $ENVL | sed -n 's/^FACTEUR_EXPEDITEUR=//p' | tail -n 1)
fi
[ -n "$CLONE" ] && [ -n "$IDENT" ] && info "review REQUEST goes to $CLONE/mailboxes/$IDENT/inbox" \
  || info "no server AI session found: the review REQUEST is written to $ETAT/REVIEW_<week>.md"

ONF=""
if [ "$ABLANC" != 1 ]; then
  systemctl cat "$SYS-veille-echec@.service" >/dev/null 2>&1 && ONF="$SYS-veille-echec@%n.service"
  systemctl cat notify-failure@.service >/dev/null 2>&1 && ONF="${ONF:+$ONF }notify-failure@%n.service"
fi
[ -n "$ONF" ] || info "no failure handler found (server watch, file 20): a RED shows in 'systemctl --failed' only"

ecrire_unites() {
  local envs="Environment=REVUE_SYS=$SYS REVUE_ETAT=$ETAT REVUE_REGISTRES=$REG REVUE_CLONE=$CLONE REVUE_IDENT=$IDENT"
  cat > "$UDIR/$U_REV.service" <<EOF
[Unit]
Description=Weekly reliability review: one REQUEST to the server AI session (kit, 29/11/2026)
${ONF:+OnFailure=$ONF}
[Service]
Type=oneshot
$envs
ExecStart=/usr/bin/python3 -I $PY demande
TimeoutStartSec=120
EOF
  cat > "$UDIR/$U_REV.timer" <<EOF
[Unit]
Description=Weekly reliability review, Monday 07:00 partner time
[Timer]
OnCalendar=Mon *-*-* 07:00:00 $TZV
Persistent=true
[Install]
WantedBy=timers.target
EOF
  cat > "$UDIR/$U_FR.service" <<EOF
[Unit]
Description=Freshness of the weekly review and of the watched registers, witness first (kit, 29/11/2026)
${ONF:+OnFailure=$ONF}
[Service]
Type=oneshot
$envs
ExecStartPre=/usr/bin/python3 -I $PY --temoin
ExecStart=/usr/bin/python3 -I $PY fraicheur
TimeoutStartSec=120
EOF
  cat > "$UDIR/$U_FR.timer" <<EOF
[Unit]
Description=Freshness of registers, every 6 hours
[Timer]
OnCalendar=*-*-* 00/6:15:00
Persistent=true
[Install]
WantedBy=timers.target
EOF
}

if [ "$ABLANC" = 1 ]; then
  ecrire_unites
  for f in "$UDIR"/*.service "$UDIR"/*.timer; do echo "---- $f"; cat "$f"; done
  python3 -I "$PY" --temoin >/dev/null 2>&1 && ok "witness: RED on a stale register, GREEN on a fresh one" || red "witness BLIND"
  exit $RED
fi

if [ "$MODE" = install ]; then
  [ -r "$ICI/revue_fiabilite.py" ] || stop "revue_fiabilite.py must be next to this file ($ICI)"
  install -d -m 755 "$LIB" "$ETAT"
  install -m 755 "$ICI/revue_fiabilite.py" "$PY"
  cmp -s "$ICI/revue_fiabilite.py" "$PY" && ok "installed $PY" || red "copy of $PY differs from the kit"
  ecrire_unites
  systemd-analyze verify "$UDIR/$U_REV.service" "$UDIR/$U_REV.timer" "$UDIR/$U_FR.service" "$UDIR/$U_FR.timer" \
    && ok "units verified by systemd-analyze" || red "systemd-analyze refuses the units"
  systemctl daemon-reload
  systemctl enable --now "$U_REV.timer" "$U_FR.timer" >/dev/null 2>&1 || red "cannot enable the timers"
  # first run now, so the freshness check is meaningful from today (once per ISO week: no duplicate)
  systemctl start "$U_REV.service" || red "$U_REV.service failed on its first run (journalctl -u $U_REV)"
fi

# checks (both modes): units loaded, timers with a next run, witness, freshness measured now
for t in "$U_REV.timer" "$U_FR.timer"; do
  [ "$(systemctl is-enabled "$t" 2>/dev/null)" = enabled ] || red "$t is not enabled"
  n=$(systemctl show -p NextElapseUSecRealtime --value "$t" 2>/dev/null)
  [ -n "$n" ] && [ "$n" != 0 ] && ok "$t next run: $n" || red "$t has no next run"
done
python3 -I "$PY" --temoin >/dev/null 2>&1 && ok "witness: RED on a stale register, GREEN on a fresh one" || red "witness BLIND"
if systemctl start "$U_FR.service"; then ok "$U_FR.service: weekly review and registers fresh"
else red "$U_FR.service is RED (journalctl -u $U_FR)"; fi
[ -r "$REG" ] || info "no $REG yet: only the weekly review is watched (see TUTORIAL_WEEKLY_RELIABILITY_REVIEW.md)"
[ "$RED" = 0 ] && echo "GREEN" || echo "RED"
exit $RED
