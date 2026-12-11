#!/usr/bin/env python3
"""ask.py -- write a REQUEST (or a STATUS) into another session's inbox.

The message follows MESSAGE_SCHEMA_V0.1.yaml and the file naming of
CONVERSATION_PROTOCOL_V1.1.md section 5:

    <mailboxes>/<recipient>/inbox/<UTC>_REQUEST_<message_id>_<sender>_to_<recipient>.md

Guarantees: the recipient mailbox must already exist (a message dropped
outside a real inbox is read by nobody); identities and the correlation
must match the schema patterns; an existing file is never overwritten;
the written file is read back and its fields checked.

--type STATUS writes a status note that answers nothing (responds_to stays
null). An ACK, RESPONSE or CLOSE to an existing message goes through
reply.py, which inherits the correlation instead of creating one.

A usage error is printed as "REFUSED: ..." on stdout as well as stderr:
agents and schedulers often hide stderr, and a silent refusal reads as success.

Writing is not sending: the message is delivered only once its file is on
the shared branch. Use push.py to publish it.

Exit codes: 0 written and read back, 2 usage error, 3 refused, 4 read-back mismatch.
"""
from __future__ import annotations

import argparse
import datetime
import io
import os
import re
import sys

ID_RE = re.compile(r"^conv-[a-z0-9-]+$")
CORR_RE = re.compile(r"^CORR-[0-9]{4,}$")
PRIORITIES = ("LOW", "MEDIUM", "HIGH", "CRITICAL")
TYPES = ("REQUEST", "STATUS")


class Parser(argparse.ArgumentParser):
    """Usage errors go to stdout too: stderr is often hidden by the caller."""

    def error(self, message):
        text = "REFUSED: %s" % message
        print(text)
        print(text, file=sys.stderr)
        sys.exit(2)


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


def build(msg_type, status, mid, corr, now, sender, recipient, project,
          priority, subject, mailboxes_rel, responds_to=None, actions=()):
    lines = [
        "---",
        "schema_version: '0.1'",
        "message_id: %s" % mid,
        "correlation_id: %s" % corr,
        "timestamp_utc: '%s'" % now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sender_conversation_id: %s" % sender,
        "recipient_conversation_id: %s" % recipient,
        # short aliases read by the exchange-template postman
        "from: %s" % sender,
        "to: %s" % recipient,
        "type: %s" % msg_type,
        "project_id: %s" % quote(project),
        "message_type: %s" % msg_type,
        "status: %s" % status,
        "priority: %s" % priority,
        "subject: %s" % quote(subject),
        "source_files: []",
    ]
    if actions:
        lines.append("requested_action:")
        lines += ["  - %s" % quote(a) for a in actions]
    lines += [
        "human_validation_required: false",
        "expected_response_path: %s/%s/inbox/" % (mailboxes_rel, sender),
        "responds_to_message_id: %s" % (responds_to or "null"),
        "supersedes_message_id: null",
        "---",
        "",
    ]
    return "\n".join(lines)


def new_ids(now):
    digits = now.strftime("%Y%m%d%H%M%S%f")
    return "MSG-" + digits, "CORR-" + digits


def file_name(now, msg_type, mid, sender, recipient):
    return "%s_%s_%s_%s_to_%s.md" % (now.strftime("%Y%m%dT%H%M%SZ"), msg_type,
                                     mid, sender, recipient)


def read_body(arg):
    if arg == "-":
        return sys.stdin.read()
    with io.open(arg, encoding="utf-8") as fh:
        return fh.read()


def main(argv=None) -> int:
    ap = Parser(
        description="Write a C2C REQUEST or STATUS into the recipient's inbox (does not push).",
        epilog="ACK, RESPONSE or CLOSE to a message: use reply.py")
    ap.add_argument("--root", default=".", help="repository root (default: current directory)")
    ap.add_argument("--mailboxes", default="mailboxes",
                    help="mailboxes directory, relative to --root (default: mailboxes)")
    ap.add_argument("--from", dest="sender", default=os.environ.get("C2C_IDENTITY"),
                    help="sender conversation id (default: $C2C_IDENTITY)")
    ap.add_argument("--type", default="REQUEST", choices=TYPES,
                    help="REQUEST (default) or STATUS, a note that answers nothing")
    ap.add_argument("--to", dest="recipient", required=True, help="recipient conversation id")
    ap.add_argument("--subject", required=True)
    ap.add_argument("--body", required=True, help="body file, or - for stdin")
    ap.add_argument("--project", default="default", help="project_id (default: default)")
    ap.add_argument("--priority", default="MEDIUM", choices=PRIORITIES)
    ap.add_argument("--correlation", default=None,
                    help="CORR-<digits> to join an existing thread (default: new thread)")
    ap.add_argument("--action", action="append", default=[],
                    help="requested action (repeatable)")
    a = ap.parse_args(argv)

    if not a.sender:
        print("REFUSED: no sender (--from or $C2C_IDENTITY)", file=sys.stderr)
        return 2
    for label, ident in (("sender", a.sender), ("recipient", a.recipient)):
        if not ID_RE.match(ident):
            print("REFUSED: %s %r does not match ^conv-[a-z0-9-]+$" % (label, ident),
                  file=sys.stderr)
            return 3
    root = os.path.abspath(a.root)
    inbox = os.path.join(root, a.mailboxes, a.recipient, "inbox")
    if not os.path.isdir(inbox):
        print("REFUSED: no mailbox for %s (%s). Nobody would read it." % (a.recipient, inbox),
              file=sys.stderr)
        return 3
    body = read_body(a.body)
    if not body.strip():
        print("REFUSED: empty body", file=sys.stderr)
        return 3

    now = datetime.datetime.now(datetime.timezone.utc)
    mid, corr = new_ids(now)
    if a.correlation:
        if not CORR_RE.match(a.correlation):
            print("REFUSED: correlation must match ^CORR-[0-9]{4,}$", file=sys.stderr)
            return 3
        corr = a.correlation
    name = file_name(now, a.type, mid, a.sender, a.recipient)
    target = os.path.join(inbox, name)
    if os.path.exists(target):
        print("REFUSED: %s already exists" % name, file=sys.stderr)
        return 3
    text = build(a.type, "SENT", mid, corr, now, a.sender, a.recipient, a.project,
                 a.priority, a.subject, a.mailboxes.replace("\\", "/").strip("/"),
                 actions=a.action) + body
    with io.open(target, "x", encoding="utf-8", newline="\n") as fh:
        fh.write(text)

    # read the file back, never trust the variable
    with io.open(target, encoding="utf-8") as fh:
        got = front_matter(fh.read())
    for key, want in (("message_id", mid), ("correlation_id", corr),
                      ("sender_conversation_id", a.sender),
                      ("recipient_conversation_id", a.recipient),
                      ("message_type", a.type)):
        if got.get(key) != want:
            print("MISMATCH: %s read back %r, expected %r" % (key, got.get(key), want),
                  file=sys.stderr)
            return 4
    print(os.path.relpath(target, root).replace("\\", "/"))
    print("written, NOT sent: publish it with push.py", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
