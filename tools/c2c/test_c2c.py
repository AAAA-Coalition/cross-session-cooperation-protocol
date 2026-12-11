#!/usr/bin/env python3
"""Witnesses for ask.py, reply.py, push.py and archive.py.

Each witness builds a throwaway world: a bare remote and clones of it.
Then each guard is broken on purpose (a mutation applied to a copy of the
tools) and the witness that covers it must turn red. A witness that stays
green against a broken guard proves nothing.

Run from the repository root:  python -I -X utf8 tools/c2c/test_c2c.py
"""
from __future__ import annotations

import datetime
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ALICE = "conv-alice-architect-001"
BOB = "conv-bob-reviewer-001"
REQUIRED = ["message_id", "correlation_id", "timestamp_utc", "sender_conversation_id",
            "recipient_conversation_id", "project_id", "message_type", "status", "priority",
            "subject", "source_files", "human_validation_required", "expected_response_path"]
NAME_RE = re.compile(r"^\d{8}T\d{6}Z_(REQUEST|STATUS|ACK|RESPONSE|CLOSE)_(MSG-[0-9]{4,})_"
                     r"(conv-[a-z0-9-]+)_to_(conv-[a-z0-9-]+)\.md$")


def sh(cwd, *args, data=None):
    p = subprocess.run(list(args), cwd=cwd, input=data, capture_output=True)
    if p.returncode:
        raise RuntimeError("%s: %s" % (" ".join(args), p.stderr.decode("utf-8", "replace")))
    return p.stdout.decode("utf-8", "replace").strip()


def tool(tools, name, args, cwd, stdin=""):
    p = subprocess.run([sys.executable, "-I", "-X", "utf8", os.path.join(tools, name)] + args,
                       cwd=cwd, input=stdin.encode("utf-8"), capture_output=True)
    return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")


def fields(path):
    out = {}
    text = io.open(path, encoding="utf-8").read()
    for line in text.split("---", 2)[1].splitlines():
        m = re.match(r"^([a-z_]+):\s*(.*?)\s*$", line)
        if m:
            out[m.group(1)] = m.group(2).strip("'\"")
    return out


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with io.open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


class World:
    """bare remote + clones a and b, both at the seed commit."""

    def __init__(self):
        self.tmp = tempfile.mkdtemp(prefix="c2c-test-")
        self.remote = os.path.join(self.tmp, "remote.git")
        sh(self.tmp, "git", "init", "-q", "--bare", "-b", "main", self.remote)
        seed = os.path.join(self.tmp, "seed")
        sh(self.tmp, "git", "init", "-q", "-b", "main", seed)
        self.config(seed)
        for who in (ALICE, BOB):
            write(os.path.join(seed, "mailboxes", who, "inbox", ".gitkeep"), "")
        write(os.path.join(seed, "shared.txt"), "line 1\nline 2\n")
        sh(seed, "git", "add", "-A")
        sh(seed, "git", "commit", "-q", "-m", "seed")
        sh(seed, "git", "push", "-q", self.remote, "main")
        self.a = self.clone("a")
        self.b = self.clone("b")

    def config(self, repo):
        sh(repo, "git", "config", "user.name", "Test")
        sh(repo, "git", "config", "user.email", "test@example.org")
        sh(repo, "git", "config", "core.autocrlf", "false")

    def clone(self, name):
        path = os.path.join(self.tmp, name)
        sh(self.tmp, "git", "clone", "-q", self.remote, path)
        self.config(path)
        return path

    def sync(self, repo):
        sh(repo, "git", "fetch", "-q")
        sh(repo, "git", "reset", "-q", "--hard", "origin/main")

    def remote_has(self, rel):
        return subprocess.run(["git", "-C", self.remote, "cat-file", "-e", "main:" + rel],
                              capture_output=True).returncode == 0

    def close(self):
        def onerror(func, path, _):
            os.chmod(path, 0o700)
            func(path)
        shutil.rmtree(self.tmp, onerror=onerror)


def ask(tools, repo, sender=ALICE, to=BOB, body="Please review shared.txt."):
    code, out, err = tool(tools, "ask.py", ["--from", sender, "--to", to, "--subject",
                                            'A "quoted" subject', "--body", "-"], repo, body)
    return code, out.strip(), err


# ---------------------------------------------------------------- witnesses

def w_ask_well_formed(tools, w):
    code, rel, _ = ask(tools, w.a)
    if code:
        return False
    m = NAME_RE.match(os.path.basename(rel))
    f = fields(os.path.join(w.a, rel))
    return bool(m and m.group(1) == "REQUEST" and m.group(3) == ALICE and m.group(4) == BOB
                and rel.startswith("mailboxes/%s/inbox/" % BOB)
                and all(k in f for k in REQUIRED)
                and f["message_id"] == m.group(2)
                and re.match(r"^CORR-[0-9]{4,}$", f["correlation_id"])
                and f["message_type"] == "REQUEST" and f["status"] == "SENT"
                and f["responds_to_message_id"] == "null"
                and f["human_validation_required"] == "false"
                and "Please review" in io.open(os.path.join(w.a, rel), encoding="utf-8").read())


def w_ask_refuses_missing_inbox(tools, w):
    code, _, _ = ask(tools, w.a, to="conv-nobody-001")
    return code == 3 and not os.path.exists(os.path.join(w.a, "mailboxes", "conv-nobody-001"))


def w_ask_refuses_empty_body(tools, w):
    return ask(tools, w.a, body="   \n")[0] == 3


def w_reply_keeps_correlation(tools, w):
    code, rel, _ = ask(tools, w.a)
    req = fields(os.path.join(w.a, rel))
    code2, rel2, _ = tool(tools, "reply.py", ["--from", BOB, "--to-message", req["message_id"],
                                              "--type", "RESPONSE", "--body", "-"], w.a, "Done.")
    if code or code2:
        return False
    rel2 = rel2.strip()
    rep = fields(os.path.join(w.a, rel2))
    return (rel2.startswith("mailboxes/%s/inbox/" % ALICE)
            and rep["correlation_id"] == req["correlation_id"]
            and rep["responds_to_message_id"] == req["message_id"]
            and rep["status"] == "RESPONDED" and rep["message_type"] == "RESPONSE"
            and NAME_RE.match(os.path.basename(rel2)) is not None)


def w_reply_refuses_ghost(tools, w):
    code, _, _ = tool(tools, "reply.py", ["--from", BOB, "--to-message", "MSG-0000",
                                          "--body", "-"], w.a, "x")
    return code == 3


def w_ask_status(tools, w):
    code, out, _ = tool(tools, "ask.py", ["--from", ALICE, "--to", BOB, "--type", "STATUS",
                                          "--subject", "State", "--body", "-"], w.a, "All green.")
    if code:
        return False
    rel = out.strip()
    m = NAME_RE.match(os.path.basename(rel))
    f = fields(os.path.join(w.a, rel))
    return bool(m and m.group(1) == "STATUS" and f["message_type"] == "STATUS"
                and f["responds_to_message_id"] == "null")


def w_usage_error_on_stdout(tools, w):
    code, out, _ = tool(tools, "ask.py", ["--bogus-option"], w.a)
    code2, out2, _ = tool(tools, "reply.py", ["--bogus-option"], w.a)
    return code == 2 and "REFUSED:" in out and code2 == 2 and "REFUSED:" in out2


def reply(tools, repo, mid, extra=()):
    return tool(tools, "reply.py", ["--from", BOB, "--to-message", mid, "--type", "RESPONSE",
                                    "--body", "-"] + list(extra), repo, "Done.")


def w_reply_refuses_duplicate(tools, w):
    _, rel, _ = ask(tools, w.a)
    mid = fields(os.path.join(w.a, rel))["message_id"]
    first = reply(tools, w.a, mid)[0]
    code, out, _ = reply(tools, w.a, mid)
    again = reply(tools, w.a, mid, ["--again"])[0]
    return first == 0 and code == 3 and "REFUSED:" in out and again == 0


def w_reply_duplicate_seen_on_origin(tools, w):
    # clone a: request published; clone b: same request. a answers and publishes;
    # b only fetches (its disk lacks the answer) and must still be refused.
    _, rel, _ = ask(tools, w.a)
    mid = fields(os.path.join(w.a, rel))["message_id"]
    if tool(tools, "push.py", ["--new-only", rel], w.a, "C2C: request\n")[0]:
        return False
    w.sync(w.b)
    code1, rel2, _ = reply(tools, w.a, mid)
    if code1 or tool(tools, "push.py", ["--new-only", rel2.strip()], w.a, "C2C: reply\n")[0]:
        return False
    sh(w.b, "git", "fetch", "-q")
    code, out, _ = reply(tools, w.b, mid)
    return code == 3 and "origin/main" in out


def w_push_named_only_and_verified(tools, w):
    _, rel, _ = ask(tools, w.a)
    write(os.path.join(w.a, "notes.txt"), "unnamed work in progress\n")
    code, out, _ = tool(tools, "push.py", ["--new-only", rel], w.a, "C2C: request\n")
    remote_tip = sh(w.remote, "git", "rev-parse", "main")
    return (code == 0 and "VERIFIED" in out and w.remote_has(rel)
            and not w.remote_has("notes.txt")
            and out.split("main: ")[1].split()[0] == remote_tip[:12])


def w_push_refuses_directory(tools, w):
    code, _, err = tool(tools, "push.py", ["mailboxes"], w.a, "msg\n")
    return code == 3 and "directory" in err


def w_push_refuses_stale_base(tools, w):
    write(os.path.join(w.b, "shared.txt"), "line 1\nline 2\nline 3 from b\n")
    code_b, _, _ = tool(tools, "push.py", ["shared.txt"], w.b, "b edits\n")
    write(os.path.join(w.a, "shared.txt"), "line 1 edited by a\nline 2\n")
    code_a, _, err = tool(tools, "push.py", ["shared.txt"], w.a, "a edits\n")
    content = sh(w.remote, "git", "show", "main:shared.txt")
    return code_b == 0 and code_a == 3 and "changed" in err and "line 3 from b" in content


def w_push_refuses_unknown_base(tools, w):
    write(os.path.join(w.a, "local.txt"), "never pushed\n")
    sh(w.a, "git", "add", "local.txt")
    sh(w.a, "git", "commit", "-q", "-m", "local only")
    _, rel, _ = ask(tools, w.a)
    code, _, err = tool(tools, "push.py", [rel], w.a, "msg\n")
    return code == 3 and "ancestor" in err


def w_push_verify_catches_misdirected_push(tools, w):
    # a push.py whose push lands on the wrong ref must be caught by the re-read
    bad = os.path.join(w.tmp, "bad-tools")
    shutil.copytree(tools, bad)
    mutate(bad, "push.py", 'refspec = "%s:refs/heads/%s" % (commit, a.branch)',
           'refspec = "%s:refs/heads/elsewhere" % commit')
    _, rel, _ = ask(tools, w.a)
    code, _, _ = tool(bad, "push.py", [rel], w.a, "msg\n")
    return code == 8 and not w.remote_has(rel)


def old_name(days, kind, mid, sender, to):
    t = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days)
    return "%s_%s_%s_%s_to_%s.md" % (t.strftime("%Y%m%dT%H%M%SZ"), kind, mid, sender, to)


def message(mid, kind, sender, to, responds="null"):
    return ("---\nmessage_id: %s\ncorrelation_id: CORR-1234\nsender_conversation_id: %s\n"
            "recipient_conversation_id: %s\nmessage_type: %s\nresponds_to_message_id: %s\n"
            "---\nbody\n" % (mid, sender, to, kind, responds))


def w_archive_moves_old_keeps_unanswered(tools, w):
    bob_in = os.path.join(w.a, "mailboxes", BOB, "inbox")
    alice_in = os.path.join(w.a, "mailboxes", ALICE, "inbox")
    names = {
        "old_status": (bob_in, old_name(60, "STATUS", "MSG-1001", ALICE, BOB),
                       message("MSG-1001", "STATUS", ALICE, BOB)),
        "old_open_req": (bob_in, old_name(90, "REQUEST", "MSG-1002", ALICE, BOB),
                         message("MSG-1002", "REQUEST", ALICE, BOB)),
        "old_done_req": (bob_in, old_name(90, "REQUEST", "MSG-1003", ALICE, BOB),
                         message("MSG-1003", "REQUEST", ALICE, BOB)),
        "answer": (alice_in, old_name(80, "RESPONSE", "MSG-1004", BOB, ALICE),
                   message("MSG-1004", "RESPONSE", BOB, ALICE, "MSG-1003")),
        "recent": (bob_in, old_name(2, "STATUS", "MSG-1005", ALICE, BOB),
                   message("MSG-1005", "STATUS", ALICE, BOB)),
    }
    rels = []
    for d, n, text in names.values():
        write(os.path.join(d, n), text)
        rels.append(os.path.relpath(os.path.join(d, n), w.a).replace("\\", "/"))
    if tool(tools, "push.py", ["--new-only"] + rels, w.a, "seed messages\n")[0]:
        return False
    w.sync(w.a)
    code, out, _ = tool(tools, "archive.py", ["--days", "30", "--apply"], w.a)
    moved = [l.strip() for l in out.splitlines() if l.startswith("    mailboxes/")]
    in_bob = set(os.listdir(bob_in))
    ok = (code == 0
          and names["old_status"][1] not in in_bob and names["old_done_req"][1] not in in_bob
          and names["old_open_req"][1] in in_bob and names["recent"][1] in in_bob
          and ".gitkeep" in in_bob and len(moved) == 6)  # 3 moves: alice's answer too
    if not ok:
        return False
    # publish the move with push.py: accepted as a move
    code, out, _ = tool(tools, "push.py", moved, w.a, "archive old messages\n")
    old_path = moved[0]
    if code or w.remote_has(old_path) or not w.remote_has(moved[1]):
        return False
    # a plain deletion is refused
    w.sync(w.a)
    os.remove(os.path.join(bob_in, names["recent"][1]))
    gone = "mailboxes/%s/inbox/%s" % (BOB, names["recent"][1])
    code, _, err = tool(tools, "push.py", [gone], w.a, "delete\n")
    return code == 3 and "DELETION" in err


def w_size_guard_trips(tools, w):
    def box_with(n):
        root = tempfile.mkdtemp(dir=w.tmp)
        inbox = os.path.join(root, "mailboxes", BOB, "inbox")
        os.makedirs(inbox)
        for i in range(n):
            io.open(os.path.join(inbox, "f%05d.md" % i), "w").close()
        return tool(tools, "archive.py", ["--root", root, "--check"], w.tmp)
    over, near, fine = box_with(1001), box_with(900), box_with(10)
    exact = box_with(1000)
    return (over[0] == 1 and "OVER" in over[1]
            and near[0] == 0 and "WARNING" in near[1]
            and exact[0] == 0
            and fine[0] == 0 and "WARNING" not in fine[1])


WITNESSES = [
    w_ask_well_formed, w_ask_refuses_missing_inbox, w_ask_refuses_empty_body,
    w_reply_keeps_correlation, w_reply_refuses_ghost,
    w_ask_status, w_usage_error_on_stdout, w_reply_refuses_duplicate,
    w_reply_duplicate_seen_on_origin,
    w_push_named_only_and_verified, w_push_refuses_directory, w_push_refuses_stale_base,
    w_push_refuses_unknown_base, w_push_verify_catches_misdirected_push,
    w_archive_moves_old_keeps_unanswered, w_size_guard_trips,
]

# (file, original, broken, witness that must turn red)
MUTATIONS = [
    ("ask.py", "if not os.path.isdir(inbox):", "if False:", w_ask_refuses_missing_inbox),
    ("ask.py", "if not body.strip():", "if False:", w_ask_refuses_empty_body),
    ("reply.py", 'corr = cited.get("correlation_id")', 'corr = "CORR-0000"',
     w_reply_keeps_correlation),
    ("reply.py", "if path is None:", "if False and path is None:", w_reply_refuses_ghost),
    ("ask.py", "name = file_name(now, a.type,", "name = file_name(now, \"REQUEST\",", w_ask_status),
    ("ask.py", "        print(text)\n        print(text, file", "        print(text, file",
     w_usage_error_on_stdout),
    ("reply.py", "if already and not a.again:", "if False:", w_reply_refuses_duplicate),
    ("reply.py", '"origin/main", "--", rel + "/"]', '"origin/nope", "--", rel + "/"]',
     w_reply_duplicate_seen_on_origin),
    ("push.py", "if os.path.isdir(full):", "if False:", w_push_refuses_directory),
    ("push.py", "if t != r and (t is None or t[1] != mine[p]):", "if False:",
     w_push_refuses_stale_base),
    ("push.py", "if not is_ancestor(root, read_on, tip):", "if False:",
     w_push_refuses_unknown_base),
    ("push.py", "if remote_sha != commit and not is_ancestor(root, commit, remote_sha):",
     "if False:", w_push_verify_catches_misdirected_push),
    ("push.py", "if t[1] not in my_blobs:", "if False:", w_archive_moves_old_keeps_unanswered),
    ("archive.py", "if not mid or mid not in answered:", "if False:",
     w_archive_moves_old_keeps_unanswered),
    ("archive.py", "if n > threshold:", "if n > threshold + 1:", w_size_guard_trips),
]


def mutate(tools_dir, name, old, new):
    path = os.path.join(tools_dir, name)
    text = io.open(path, encoding="utf-8").read()
    if old not in text:
        raise AssertionError("mutation target not found in %s: %s" % (name, old))
    io.open(path, "w", encoding="utf-8", newline="\n").write(text.replace(old, new, 1))


def run(witness, tools):
    w = World()
    try:
        return bool(witness(tools, w))
    except Exception as exc:  # a crash is a red witness
        print("      (%s: %s)" % (type(exc).__name__, str(exc)[:160]))
        return False
    finally:
        w.close()


def main() -> int:
    failures = 0
    print("witnesses")
    for wf in WITNESSES:
        ok = run(wf, HERE)
        failures += not ok
        print("  %-5s %s" % ("PASS" if ok else "FAIL", wf.__name__))
    print("mutations (each must turn its witness red)")
    for name, old, new, wf in MUTATIONS:
        tmp = tempfile.mkdtemp(prefix="c2c-mut-")
        try:
            broken = os.path.join(tmp, "tools")
            shutil.copytree(HERE, broken, ignore=shutil.ignore_patterns("__pycache__"))
            mutate(broken, name, old, new)
            red = not run(wf, broken)
        except AssertionError as exc:
            print("      (%s)" % exc)
            red = False
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        failures += not red
        print("  %-5s %s: %s -> %s" % ("RED" if red else "GREEN!", name, old[:50], wf.__name__))
    total = len(WITNESSES) + len(MUTATIONS)
    print("%d/%d checks as expected" % (total - failures, total))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
