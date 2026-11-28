#!/usr/bin/env python3
"""reply.py -- answer a C2C message with ACK, RESPONSE or CLOSE.

The correlation is not typed: it is READ from the cited message, so a reply
cannot drift onto another thread. The cited message must really exist in the
replier's own mailbox (inbox/ or archive/) and be addressed to the replier.
The reply goes to the cited message's sender, with responds_to_message_id set.

Exit codes: 0 written and read back, 2 usage error, 3 refused, 4 read-back mismatch.
"""
from __future__ import annotations

import argparse
import datetime
import glob
import io
import os
import re
import sys

ID_RE = re.compile(r"^conv-[a-z0-9-]+$")
STATUS_FOR = {"ACK": "ACKNOWLEDGED", "RESPONSE": "RESPONDED", "CLOSE": "CLOSED"}
PRIORITIES = ("LOW", "MEDIUM", "HIGH", "CRITICAL")


def front_matter(text: str) -> dict:
    """Flat YAML front matter as {key: string}. Quotes stripped."""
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


def quote(s: str) -> str:
    return '"%s"' % s.replace("\\", "/").replace('"', "'").replace("\n", " ")


def find_message(mailbox: str, message_id: str):
    """(path, fields) of the message with this id in one mailbox, else (None, None)."""
    pattern = "*%s*.md" % glob.escape(message_id)
    by_name = (glob.glob(os.path.join(mailbox, "inbox", pattern)) +
               glob.glob(os.path.join(mailbox, "archive", "**", pattern), recursive=True))
    everything = (glob.glob(os.path.join(mailbox, "inbox", "*.md")) +
                  glob.glob(os.path.join(mailbox, "archive", "**", "*.md"), recursive=True))
    # the name only sorts the search; the header decides
    for path in by_name + everything:
        try:
            with io.open(path, encoding="utf-8", errors="replace") as fh:
                fields = front_matter(fh.read(8000))
        except OSError:
            continue
        if fields.get("message_id") == message_id:
            return path, fields
    return None, None


def sender_of(f: dict):
    return f.get("sender_conversation_id") or f.get("from")


def recipient_of(f: dict):
    return f.get("recipient_conversation_id") or f.get("to")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Answer a C2C message (ACK, RESPONSE or CLOSE), keeping its correlation.")
    ap.add_argument("--root", default=".", help="repository root (default: current directory)")
    ap.add_argument("--mailboxes", default="mailboxes",
                    help="mailboxes directory, relative to --root (default: mailboxes)")
    ap.add_argument("--from", dest="sender", default=os.environ.get("C2C_IDENTITY"),
                    help="replier conversation id (default: $C2C_IDENTITY)")
    ap.add_argument("--to-message", required=True, help="message_id being answered")
    ap.add_argument("--type", default="RESPONSE", choices=sorted(STATUS_FOR))
    ap.add_argument("--subject", default=None, help="default: 'Re: <cited subject>'")
    ap.add_argument("--body", required=True, help="body file, or - for stdin")
    ap.add_argument("--priority", default="MEDIUM", choices=PRIORITIES)
    a = ap.parse_args(argv)

    if not a.sender or not ID_RE.match(a.sender):
        print("REFUSED: replier id missing or not ^conv-[a-z0-9-]+$", file=sys.stderr)
        return 2
    root = os.path.abspath(a.root)
    boxes = os.path.join(root, a.mailboxes)
    path, cited = find_message(os.path.join(boxes, a.sender), a.to_message)
    if path is None:
        print("REFUSED: no message %s in the mailbox of %s. A reply never cites a ghost."
              % (a.to_message, a.sender), file=sys.stderr)
        return 3
    if recipient_of(cited) != a.sender:
        print("REFUSED: %s is addressed to %s, not to %s"
              % (a.to_message, recipient_of(cited), a.sender), file=sys.stderr)
        return 3
    corr = cited.get("correlation_id")
    recipient = sender_of(cited)
    if not corr or not recipient or not ID_RE.match(recipient):
        print("REFUSED: cited message has no usable correlation_id or sender", file=sys.stderr)
        return 3
    inbox = os.path.join(boxes, recipient, "inbox")
    if not os.path.isdir(inbox):
        print("REFUSED: no mailbox for %s (%s)" % (recipient, inbox), file=sys.stderr)
        return 3
    body = sys.stdin.read() if a.body == "-" else io.open(a.body, encoding="utf-8").read()
    if not body.strip():
        print("REFUSED: empty body", file=sys.stderr)
        return 3

    now = datetime.datetime.now(datetime.timezone.utc)
    mid = "MSG-" + now.strftime("%Y%m%d%H%M%S%f")
    subject = a.subject or "Re: %s" % cited.get("subject", "")
    name = "%s_%s_%s_%s_to_%s.md" % (now.strftime("%Y%m%dT%H%M%SZ"), a.type, mid,
                                     a.sender, recipient)
    target = os.path.join(inbox, name)
    rel = a.mailboxes.replace("\\", "/").strip("/")
    head = "\n".join([
        "---",
        "schema_version: '0.1'",
        "message_id: %s" % mid,
        "correlation_id: %s" % corr,
        "timestamp_utc: '%s'" % now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sender_conversation_id: %s" % a.sender,
        "recipient_conversation_id: %s" % recipient,
        "from: %s" % a.sender,
        "to: %s" % recipient,
        "type: %s" % a.type,
        "project_id: %s" % quote(cited.get("project_id", "default")),
        "message_type: %s" % a.type,
        "status: %s" % STATUS_FOR[a.type],
        "priority: %s" % a.priority,
        "subject: %s" % quote(subject),
        "source_files: []",
        "human_validation_required: false",
        "expected_response_path: %s/%s/inbox/" % (rel, a.sender),
        "responds_to_message_id: %s" % a.to_message,
        "supersedes_message_id: null",
        "---",
        "",
    ])
    if os.path.exists(target):
        print("REFUSED: %s already exists" % name, file=sys.stderr)
        return 3
    with io.open(target, "x", encoding="utf-8", newline="\n") as fh:
        fh.write(head + body)

    with io.open(target, encoding="utf-8") as fh:
        got = front_matter(fh.read())
    for key, want in (("correlation_id", corr), ("responds_to_message_id", a.to_message),
                      ("message_id", mid), ("recipient_conversation_id", recipient)):
        if got.get(key) != want:
            print("MISMATCH: %s read back %r, expected %r" % (key, got.get(key), want),
                  file=sys.stderr)
            return 4
    print(os.path.relpath(target, root).replace("\\", "/"))
    print("written, NOT sent: publish it with push.py (correlation %s inherited)" % corr,
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
