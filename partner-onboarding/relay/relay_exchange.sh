#!/bin/bash
# relay_exchange.sh -- on the OWNER's server, every 10 min (exchange-relay.timer).
# Reads OUR inbox in a per-pair exchange repository and copies each NEW message to a local
# destination, so that a partner's message reaches us without anyone checking by hand (the first
# STATUS of the first partner was found only by manual reading).
# Read-only on the exchange side: use a deploy key WITHOUT write access. Nothing is ever written to
# the exchange repository here. A message is forwarded once (state file).
#
# Configuration (environment, e.g. /etc/exchange-relay.conf loaded by the unit):
#   RELAY_REPO     exchange repository URL (required), e.g. git@github.com:Owner-Org/example-exchange.git
#   RELAY_INBOX    our inbox in it (required), e.g. mailboxes/conv-owner-architect-001/inbox
#   RELAY_DEST     local folder that receives the new messages (required)
#   RELAY_KEY      ssh key used ONLY for the exchange repository (optional)
#   RELAY_STATE    state folder (default /var/lib/exchange-relay)
#   RELAY_PREFIX   prefix added to each copied file name (default EXCHANGE_)
#   RELAY_DELIVER  optional command run with the copied paths as arguments (for example a script that
#                  commits them into your own mailbox repository). If it fails, the copies are removed
#                  and nothing is marked seen: the next run tries again.
# Exit: 0 nothing new or all relayed; 1 delivery failed; 2 exchange repository unreadable or bad configuration.
set -u
: "${RELAY_REPO:?RELAY_REPO is required}" "${RELAY_INBOX:?RELAY_INBOX is required}" "${RELAY_DEST:?RELAY_DEST is required}"
STATE="${RELAY_STATE:-/var/lib/exchange-relay}"
PREFIX="${RELAY_PREFIX:-EXCHANGE_}"
# The exchange key is used ONLY for the exchange repository: exported globally, it once also hit
# another repository's fetch -> "Repository not found".
GX() {
  if [ -n "${RELAY_KEY:-}" ]; then GIT_SSH_COMMAND="ssh -i $RELAY_KEY -o IdentitiesOnly=yes -o BatchMode=yes" git "$@"
  else GIT_SSH_COMMAND="ssh -o BatchMode=yes" git "$@"; fi
}
mkdir -p "$STATE" "$RELAY_DEST" || exit 2
touch "$STATE/seen.txt"
C="$STATE/clone"
if [ -d "$C/.git" ]; then
  GX -C "$C" fetch -q origin main && git -C "$C" reset -q --hard origin/main || { echo "FAILED reading the exchange repository"; exit 2; }
else
  GX clone -q "$RELAY_REPO" "$C" || { echo "FAILED cloning the exchange repository"; exit 2; }
fi
NEW=()
for f in "$C/$RELAY_INBOX"/*.md; do
  [ -e "$f" ] || continue
  n=$(basename "$f")
  grep -qxF "$n" "$STATE/seen.txt" || NEW+=("$n")
done
echo "messages in our exchange inbox: $(ls "$C/$RELAY_INBOX"/*.md 2>/dev/null | wc -l) ; new: ${#NEW[@]}"
[ ${#NEW[@]} -eq 0 ] && exit 0
COPIED=()
for n in "${NEW[@]}"; do
  cp -f "$C/$RELAY_INBOX/$n" "$RELAY_DEST/$PREFIX$n" && COPIED+=("$RELAY_DEST/$PREFIX$n")
done
RC=0
if [ -n "${RELAY_DELIVER:-}" ]; then
  if $RELAY_DELIVER "${COPIED[@]}"; then
    printf '%s\n' "${NEW[@]}" >> "$STATE/seen.txt"; echo "relayed and delivered: ${#COPIED[@]}"
  else
    echo "DELIVERY FAILED: nothing marked seen, copies removed, new try at the next run"; RC=1
    rm -f "${COPIED[@]}"
  fi
else
  printf '%s\n' "${NEW[@]}" >> "$STATE/seen.txt"; echo "relayed: ${#COPIED[@]}"
fi
exit "$RC"
