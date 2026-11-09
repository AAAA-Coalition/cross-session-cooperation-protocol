#!/bin/bash
# create_exchange_repo.sh -- creates the PRIVATE per-pair exchange repository from exchange-template/.
#
#   bash tools/create_exchange_repo.sh --dry-run partner.json            shows what would be done, creates nothing
#   bash tools/create_exchange_repo.sh --create  partner.json            creates the repository and pushes the model
#   bash tools/create_exchange_repo.sh --stage   partner.json <folder>   only builds the content into <folder> (no GitHub)
#
# partner.json gives: exchange_repo (owner/name), identity and owner_identity (one mailbox each).
# The content: the empty mailboxes, verdicts/, the README, the guard (GitHub Actions) and setup/
# (the PC installer, its scripts and partner.json, read once by pc/bootstrap.ps1).
# Nobody is invited here: the partner's access (member or deploy key) is given AFTERWARDS, by the
# owners of each side.
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
MODEL="$HERE/exchange-template"
mode="${1:---dry-run}"; params="${2:-}"
[ -f "$params" ] || { echo "usage: $0 --dry-run|--create|--stage partner.json [folder]"; exit 2; }
PY3=$(command -v python3 || command -v python)
# tr removes the carriage return a Windows python puts at the end of the line.
read -r target ident owner < <("$PY3" - "$params" <<'PY' | tr -d '\r'
import json, sys
d = json.load(open(sys.argv[1], encoding="utf-8"))
print(d.get("exchange_repo") or "-", d.get("identity") or "-", d.get("owner_identity") or "-")
PY
)
for v in "$target" "$ident" "$owner"; do [ "$v" != - ] || { echo "partner.json: exchange_repo, identity and owner_identity are required"; exit 2; }; done
case "$ident$owner" in *[!a-z0-9-]*) echo "identities must be lowercase letters, digits and dashes"; exit 2;; esac
export GIT_TERMINAL_PROMPT=0 GCM_INTERACTIVE=never

stage() {  # stage <folder>
  local T="$1"
  mkdir -p "$T"
  cp -r "$MODEL/README.md" "$MODEL/.github" "$MODEL/verdicts" "$T/"
  for i in "$owner" "$ident"; do mkdir -p "$T/mailboxes/$i/inbox"; touch "$T/mailboxes/$i/inbox/.gitkeep"; done
  mkdir -p "$T/setup/gestures"
  cp "$HERE"/pc/*.ps1 "$HERE"/pc/*.py "$T/setup/"
  cp "$HERE"/pc/gestures/*.ps1 "$T/setup/gestures/"
  cp "$params" "$T/setup/partner.json"
}

if [ "$mode" = --stage ]; then
  [ -n "${3:-}" ] || { echo "--stage needs a folder"; exit 2; }
  stage "$3"; ( cd "$3" && find . -type f | sort ); exit 0
fi
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
stage "$T"
echo "content of $target:"; ( cd "$T" && find . -type f | sort )
if [ "$mode" != --create ]; then
  echo "DRY RUN: nothing created. To create: $0 --create $params"
  exit 0
fi
cd "$T"
git init -q -b main
git add -A
git -c user.name="exchange setup" -c user.email="setup@exchange.invalid" commit -q -m "Per-pair exchange repository: empty mailboxes, verdicts, guard, setup"
gh repo create "$target" --private --source . --push --description "Per-pair exchange: messages and health verdicts only, never data"
echo "created: https://github.com/$target (private). Next: give the partner's access (member or deploy key)."
