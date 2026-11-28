#!/usr/bin/env python3
"""archive.py -- keep C2C mailboxes listable: move old processed messages from
inbox/ to archive/YYYY-MM/, and check directory sizes.

Why: the GitHub contents API lists at most 1000 entries per directory, in
alphabetical order. Message names start with their UTC timestamp, so the
entries cut off are the most RECENT ones. Above 1000 files a mailbox goes
silent for any reader using that API, with no error anywhere.

What it never does:
  - delete anything (a move can be undone, a deletion cannot);
  - archive a REQUEST that no RESPONSE or CLOSE answers, however old:
    an unanswered request moved to an archive is a lost request;
  - archive a file whose name carries no protocol timestamp;
  - leave an inbox without its .gitkeep (git drops empty directories).

Modes:
  archive.py                    dry run, prints what would move
  archive.py --apply            moves the files (publish them with push.py)
  archive.py --check            counts entries; exit 1 above --threshold

--check exit codes: 0 all under the threshold (warnings above threshold-margin
are printed), 1 at least one directory over the threshold or not countable.
"""
from __future__ import annotations

import argparse
import datetime
import io
import os
import re
import shutil
import sys

STAMP = re.compile(r"^(\d{8})T(\d{6})Z_([A-Z_]+?)_")
KEEP = ".gitkeep"


def front_matter(text: str) -> dict:
    if not text.startswith("---"):
        return {}
    out = {}
    for line in text.splitlines()[1:]:
        if line.strip() == "---":
            break
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*):\s*(.*?)\s*$", line)
        if m:
            v = m.group(2)
            if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
                v = v[1:-1]
            out[m.group(1)] = v
    return out


def stamp_of(name: str):
    """Full UTC timestamp from the file name (the protocol imposes it)."""
    m = STAMP.match(name)
    if not m:
        return None
    try:
        return datetime.datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S").replace(
            tzinfo=datetime.timezone.utc)
    except ValueError:
        return None


def read_fields(path):
    try:
        with io.open(path, encoding="utf-8", errors="replace") as fh:
            return front_matter(fh.read(8000))
    except OSError:
        return {}


def answered_ids(boxes: str) -> set:
    """message_ids that a RESPONSE or CLOSE answers, in any mailbox."""
    done = set()
    for top, _, names in os.walk(boxes):
        for n in names:
            if n.endswith(".md") and ("_RESPONSE_" in n or "_CLOSE_" in n):
                r = read_fields(os.path.join(top, n)).get("responds_to_message_id", "")
                if r and r.lower() not in ("null", "none"):
                    done.add(r)
    return done


def plan(mailbox: str, cutoff, answered: set):
    """(to_move [(name, stamp)], kept_requests, undated)."""
    inbox = os.path.join(mailbox, "inbox")
    move, kept, undated = [], [], []
    if not os.path.isdir(inbox):
        return move, kept, undated
    for name in sorted(os.listdir(inbox)):
        if name.startswith(".") or not name.endswith(".md"):
            continue
        when = stamp_of(name)
        if when is None:
            undated.append(name)
            continue
        if when >= cutoff:
            continue
        if "_REQUEST_" in name:
            mid = read_fields(os.path.join(inbox, name)).get("message_id")
            if not mid or mid not in answered:  # closed by default when unreadable
                kept.append(name)
                continue
        move.append((name, when))
    return move, kept, undated


def apply_moves(mailbox: str, moves) -> list:
    done = []
    for name, when in moves:
        dest_dir = os.path.join(mailbox, "archive", when.strftime("%Y-%m"))
        dest = os.path.join(dest_dir, name)
        if os.path.exists(dest):
            continue  # never overwrite an archived copy
        os.makedirs(dest_dir, exist_ok=True)
        shutil.move(os.path.join(mailbox, "inbox", name), dest)
        done.append((os.path.join(mailbox, "inbox", name), dest))
    keep = os.path.join(mailbox, "inbox", KEEP)
    if os.path.isdir(os.path.dirname(keep)) and not os.path.exists(keep):
        io.open(keep, "w", encoding="utf-8").close()
    return done


def check(boxes: str, threshold: int, margin: int) -> int:
    over, warn, unknown = [], [], []
    for box in sorted(os.listdir(boxes)):
        base = os.path.join(boxes, box)
        if not os.path.isdir(base):
            continue
        dirs = [os.path.join(base, "inbox")]
        arch = os.path.join(base, "archive")
        if os.path.isdir(arch):
            dirs.append(arch)
            dirs += [os.path.join(arch, d) for d in sorted(os.listdir(arch))
                     if os.path.isdir(os.path.join(arch, d))]
        for d in dirs:
            if not os.path.isdir(d):
                continue
            try:
                n = len(os.listdir(d))
            except OSError as exc:
                unknown.append(d)  # an uncountable directory is not "fine"
                print("UNKNOWN  %s: %s" % (d, exc))
                continue
            rel = os.path.relpath(d, boxes).replace("\\", "/")
            if n > threshold:
                over.append(rel)
                state = "OVER    "
            elif n > threshold - margin:
                warn.append(rel)
                state = "WARNING "
            else:
                state = "ok      "
            if state != "ok      " or os.path.basename(d) == "inbox":
                print("%s %-60s %5d entries (limit %d)" % (state, rel, n, threshold))
    if over:
        print("OVER: %d directory(ies) above %d entries: the newest messages are invisible "
              "to API listings. Run archive.py --apply." % (len(over), threshold))
    if warn:
        print("WARNING: %d directory(ies) within %d of the limit: archive soon."
              % (len(warn), margin))
    return 1 if (over or unknown) else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Archive old processed C2C messages; --check guards directory sizes.")
    ap.add_argument("--root", default=".", help="repository root (default: current directory)")
    ap.add_argument("--mailboxes", default="mailboxes",
                    help="mailboxes directory, relative to --root (default: mailboxes)")
    ap.add_argument("--days", type=float, default=30.0, help="minimum age (default: 30)")
    ap.add_argument("--mailbox", default=None, help="only this conversation id")
    ap.add_argument("--apply", action="store_true", help="move files (default: dry run)")
    ap.add_argument("--check", action="store_true", help="size guard only")
    ap.add_argument("--threshold", type=int, default=1000, help="max entries (default: 1000)")
    ap.add_argument("--margin", type=int, default=200, help="warn within this margin (default: 200)")
    a = ap.parse_args(argv)

    boxes = os.path.join(os.path.abspath(a.root), a.mailboxes)
    if not os.path.isdir(boxes):
        print("REFUSED: no mailboxes directory at %s" % boxes, file=sys.stderr)
        return 2
    if a.check:
        return check(boxes, a.threshold, a.margin)

    cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=a.days)
    answered = answered_ids(boxes)  # answers may live in any mailbox
    total, moved_paths = 0, []
    for box in sorted(os.listdir(boxes)):
        mailbox = os.path.join(boxes, box)
        if not os.path.isdir(mailbox) or (a.mailbox and box != a.mailbox):
            continue
        moves, kept, undated = plan(mailbox, cutoff, answered)
        if not (moves or kept or undated):
            continue
        print("%-50s %d to archive, %d unanswered REQUEST kept, %d undated kept"
              % (box, len(moves), len(kept), len(undated)))
        for n in kept:
            print("    KEPT (unanswered): %s" % n)
        if a.apply:
            moved_paths += apply_moves(mailbox, moves)
        total += len(moves)
    root = os.path.abspath(a.root)
    if a.apply:
        print("%d message(s) moved. Publish the move with:" % len(moved_paths))
        print("  python tools/c2c/push.py --root %s <old and new paths> < message.txt" % a.root)
        for old, new in moved_paths:
            print("    %s" % os.path.relpath(old, root).replace("\\", "/"))
            print("    %s" % os.path.relpath(new, root).replace("\\", "/"))
    else:
        print("DRY RUN: %d message(s) would move. Add --apply." % total)
    return 0


if __name__ == "__main__":
    sys.exit(main())
