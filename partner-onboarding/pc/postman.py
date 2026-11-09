#!/usr/bin/env python3
"""Postman: carries the mail of the exchange repository, without AI and without any subscription.

Why: the partner's Claude session (desktop app, folder mounted) can WRITE a message file into
the folder, but may have no shell to run git. The postman does the rest, every 10 minutes:
  1. SEND: NEW .md files under mailboxes/*/inbox/ (untracked by git) are added, committed and
     pushed. Nothing else: an existing file that was modified or deleted is NEVER pushed, it is
     reported RED.
  2. RECEIVE: git pull --rebase, so that new messages appear in the folder.
Before sending, it refuses (RED, not sent): a message containing an IPv4 address, and the older
drafts of a message written twice (same name apart from the timestamp: the newest one leaves alone).
Approval happens upstream: the session writes the file only after the partner agreed. The
repository's guard (GitHub Actions) remains the safety net.
It also writes POSTMAN_STATUS.txt (excluded from git) so that a session without git can read
what is really on main.

Usage: python postman.py [--repo PATH] [--log FILE] | --witness
Exit: 0 nothing to do or everything carried; 1 a RED (push refused, modified file...); 2 repository not found.
"""
import datetime
import os
import re
import subprocess
import sys
import tempfile

DEFAULT_REPO = os.path.join(os.path.expanduser("~"), "example-exchange")
STATUS = "POSTMAN_STATUS.txt"
IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
TIMESTAMP = re.compile(r"\d{8}T\d{6}Z")


def git(repo, *args, timeout=60):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")
    r = subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout, env=env, stdin=subprocess.DEVNULL)
    return r.returncode, (r.stdout + r.stderr).strip()


def note(log, text):
    line = "%s  %s" % (datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), text)
    print(line)
    if log:
        with open(log, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")


def is_message(path):
    p = path.replace("\\", "/").split("/")
    return len(p) == 4 and p[0] == "mailboxes" and p[2] == "inbox" and p[3].endswith(".md")


def run_once(repo, log=None):
    if not os.path.isdir(os.path.join(repo, ".git")):
        note(log, "RED repository not found: %s" % repo)
        return 2
    red = False
    c, st = git(repo, "status", "--porcelain", "--untracked-files=all")
    new, refused = [], []
    for line in st.splitlines():
        state, path = line[:2], line[3:].strip().strip('"')
        if path == STATUS:
            continue
        if state == "??" and is_message(path):
            new.append(path)
        elif line.strip():
            refused.append(line.strip())
    for r in refused:
        note(log, "RED not carried (only NEW messages leave): %s" % r)
        red = True
    # A REPLACED draft: two files for the same message (same name apart from the timestamp)
    # -> only the most recent one leaves.
    by_key = {}
    for p in new:
        key = (os.path.dirname(p), TIMESTAMP.sub("T", os.path.basename(p)))
        by_key.setdefault(key, []).append(p)
    keep = []
    for key, paths in by_key.items():
        paths.sort()
        keep.append(paths[-1])
        for old in paths[:-1]:
            note(log, "RED replaced draft, NOT sent (the most recent one leaves alone): %s" % old)
            red = True
    new = sorted(keep)
    # An IPv4 address in an outgoing message -> RED, not sent (a first draft once carried the
    # address of the partner's server).
    clean = []
    for p in new:
        try:
            with open(os.path.join(repo, p), encoding="utf-8", errors="replace") as fh:
                found = IPV4.search(fh.read())
        except OSError:
            found = None
        if found:
            note(log, "RED IP address in the message, NOT sent: %s" % p)
            red = True
        else:
            clean.append(p)
    new = clean
    before = git(repo, "rev-parse", "HEAD")[1]
    sent = 0
    if new:
        git(repo, "add", "--", *new)
        c, s = git(repo, "commit", "-q", "-m", "exchange: %d message(s) from the partner's session" % len(new), "--", *new)
        if c:
            git(repo, "reset", "-q", "--", *new)   # never leave a half-prepared sending behind
            note(log, "RED commit: %s" % s[-200:])
            return 1
    c, s = git(repo, "pull", "--rebase", "--autostash", "-q", timeout=120)
    if c:
        note(log, "RED pull --rebase: %s" % s[-200:])
        git(repo, "rebase", "--abort")
        return 1
    if new:
        c, s = git(repo, "push", "-q", "origin", "HEAD:main", timeout=120)
        if c:
            note(log, "RED push refused: %s" % s[-300:])
            return 1
        git(repo, "fetch", "-q", "origin")
        c, _ = git(repo, "merge-base", "--is-ancestor", "HEAD", "origin/main")
        if c:
            note(log, "RED push not verified: HEAD is not on origin/main")
            return 1
        sent = len(new)
    c, received = git(repo, "diff", "--name-only", "--diff-filter=A", before, "HEAD", "--", "mailboxes")
    received = [f for f in received.splitlines() if is_message(f) and f not in new]
    note(log, "%s sent %d, received %d%s" % ("RED" if red else "GREEN", sent, len(received),
                                            "".join("\n    received: " + f for f in received)))
    write_status(repo, red)
    return 1 if red else 0


def write_status(repo, red):
    """A file the partner's session (which has no git) can read: what is REALLY on main. Excluded
    from git (.git/info/exclude), so never pushed nor reported as an intruder. Without it, a session
    once believed unsent a message that was already on main."""
    try:
        excl = os.path.join(repo, ".git", "info", "exclude")
        os.makedirs(os.path.dirname(excl), exist_ok=True)
        content = open(excl, encoding="utf-8").read() if os.path.exists(excl) else ""
        if STATUS not in content.split():
            with open(excl, "a", encoding="utf-8") as fh:
                fh.write("\n" + STATUS + "\n")
        _, log = git(repo, "log", "origin/main", "-8", "--name-only", "--format=--- %h %ad %s", "--date=format:%Y-%m-%d %H:%M UTC%z")
        lines = ["Postman status (written by the script, read-only for the Claude session).",
                 "Last run: %s, result %s." % (datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), "RED, see postman.log" if red else "GREEN"),
                 "A message file listed below is ON MAIN, so it has been delivered. Files stay in this folder after sending; that is normal.",
                 "", "Last commits on main, with their files:", log]
        with open(os.path.join(repo, STATUS), "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
    except OSError:
        pass


def witness():
    """Five cases on a throw-away repository."""
    ok = 0
    with tempfile.TemporaryDirectory() as t:
        run = lambda *c, cwd=t: subprocess.run(list(c), cwd=cwd, capture_output=True, text=True)
        bare, a, b = (os.path.join(t, x) for x in ("bare.git", "a", "b"))
        run("git", "init", "-q", "--bare", "-b", "main", bare)
        for d in (a, b):
            run("git", "clone", "-q", bare, d)
            run("git", "config", "user.email", "t@t", cwd=d)
            run("git", "config", "user.name", "t", cwd=d)
        os.makedirs(os.path.join(b, "mailboxes", "x", "inbox"))
        open(os.path.join(b, "README.md"), "w").write("r\n")
        open(os.path.join(b, "mailboxes", "x", "inbox", "in1.md"), "w").write("m\n")
        run("git", "add", "-A", cwd=b); run("git", "commit", "-qm", "init", cwd=b); run("git", "push", "-q", "origin", "HEAD:main", cwd=b)
        run("git", "pull", "-q", "origin", "main", cwd=a)
        run("git", "branch", "--set-upstream-to=origin/main", cwd=a)
        open(os.path.join(b, "mailboxes", "x", "inbox", "in2.md"), "w").write("m2\n")
        run("git", "add", "-A", cwd=b); run("git", "commit", "-qm", "m2", cwd=b); run("git", "push", "-q", "origin", "HEAD:main", cwd=b)
        os.makedirs(os.path.join(a, "mailboxes", "y", "inbox"))
        open(os.path.join(a, "mailboxes", "y", "inbox", "out.md"), "w").write("e\n")
        log = lambda: run("git", "--git-dir", bare, "log", "--name-only", "--format=", "main").stdout
        c1 = run_once(a) == 0 and "mailboxes/y/inbox/out.md" in log() \
            and os.path.exists(os.path.join(a, "mailboxes", "x", "inbox", "in2.md"))
        open(os.path.join(a, "README.md"), "w").write("modified\n")
        open(os.path.join(a, "other.txt"), "w").write("x\n")
        c2 = run_once(a) == 1 and "other.txt" not in log()
        run("git", "checkout", "-q", "--", "README.md", cwd=a); os.remove(os.path.join(a, "other.txt"))
        inbox = os.path.join(a, "mailboxes", "y", "inbox")
        open(os.path.join(inbox, "ip.md"), "w").write("server at 203.0.113.7\n")
        c3 = run_once(a) == 1 and "ip.md" not in log()
        os.remove(os.path.join(inbox, "ip.md"))
        open(os.path.join(inbox, "20261109T100000Z_STATUS_HELLO.md"), "w").write("draft 1\n")
        open(os.path.join(inbox, "20261109T101500Z_STATUS_HELLO.md"), "w").write("draft 2\n")
        c4 = run_once(a) == 1 and "20261109T101500Z_STATUS_HELLO.md" in log() and "20261109T100000Z_STATUS_HELLO.md" not in log()
        c5 = run_once(os.path.join(t, "absent")) == 2
        for name, c in (("a new message is pushed AND an incoming message is received", c1),
                        ("modified file / file outside a mailbox: RED, never pushed", c2),
                        ("an IPv4 address in a message: RED, not pushed", c3),
                        ("two drafts of one message: only the newest is pushed", c4),
                        ("repository not found: exit 2", c5)):
            print("  %s  %s" % ("ok  " if c else "FAIL", name))
            ok += c
    print("witness %d/5" % ok)
    return 0 if ok == 5 else 1


if __name__ == "__main__":
    if "--witness" in sys.argv:
        sys.exit(witness())
    a = sys.argv
    repo = a[a.index("--repo") + 1] if "--repo" in a else DEFAULT_REPO
    log = a[a.index("--log") + 1] if "--log" in a else None
    sys.exit(run_once(repo, log))
