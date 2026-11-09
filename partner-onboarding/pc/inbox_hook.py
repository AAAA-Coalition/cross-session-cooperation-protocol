#!/usr/bin/env python3
"""Claude Code UserPromptSubmit hook: announces the NEW messages of my mailbox, once.

What it prints on stdout is added to the session's context by Claude Code.
- Settings   : inbox_hook.json beside the script ({"repo", "identity", "mailboxes"}), written by
               the installer; each environment variable below wins over it.
- Repository : EXCHANGE_REPO (default ~/example-exchange), a clone of the exchange repository.
- Identity   : SESSION_IDENTITY (required; without it, the hook stays silent).
- Mailboxes  : MAILBOXES (default "mailboxes") -> <repo>/<MAILBOXES>/<identity>/inbox/
- Reading    : origin/main after a bounded fetch (8 s), NOT the working copy: a clone that is behind
               or in conflict hides no message. Nothing is merged. Files present only locally
               (not pushed yet) are read too.
- State      : %LOCALAPPDATA%/exchange-inbox/seen-<identity>.json (or ~/.exchange-inbox/). An
               announced message is marked seen: it appears once. INBOX_READ_ONLY=1 reads without
               marking (a check must not "consume" the announcement meant for the session).
- Failures   : a fetch that fails is not "nothing new": the hook SAYS so.
Test: python inbox_hook.py --witness   (throw-away repository, 4 cases, exit 0 if all pass)
"""
import json
import os
import subprocess
import sys
import tempfile


def _settings():
    """inbox_hook.json beside the script (written by the installer); environment variables win."""
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "inbox_hook.json"), encoding="utf-8-sig") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


_S = _settings()
REPO = os.path.expanduser(os.environ.get("EXCHANGE_REPO") or _S.get("repo") or os.path.join("~", "example-exchange"))
IDENTITY = os.environ.get("SESSION_IDENTITY") or _S.get("identity", "")
MAILBOXES = (os.environ.get("MAILBOXES") or _S.get("mailboxes") or "mailboxes").strip("/\\")
MAX_SHOWN = 10


def _state_dir():
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".exchange-inbox")
    d = os.path.join(base, "exchange-inbox") if os.environ.get("LOCALAPPDATA") else base
    os.makedirs(d, exist_ok=True)
    return d


def _git(args, timeout=15):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")
    return subprocess.run(["git", "-C", REPO] + args, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout, env=env,
                          stdin=subprocess.DEVNULL)


def _header(text):
    """'key: value' lines at the top (YAML front matter or a simple header)."""
    h = {}
    for line in text.splitlines()[:30]:
        s = line.strip()
        if s in ("---", ""):
            continue
        if ":" in s and not s.startswith("#"):
            k, v = s.split(":", 1)
            h[k.strip().lower()] = v.strip().strip('"')
    return h


def list_messages(identity):
    """Returns (messages, warning). messages = {name: text}."""
    warn = ""
    prefix = "%s/%s/inbox/" % (MAILBOXES, identity)
    msgs = {}
    try:
        f = _git(["fetch", "-q", "origin"], timeout=8)
        if f.returncode:
            warn = "fetch failed (%s): reading the last known copy of origin." % f.stderr.strip()[-120:]
    except subprocess.TimeoutExpired:
        warn = "fetch too long (8 s): reading the last known copy of origin."
    try:
        t = _git(["ls-tree", "-r", "--name-only", "origin/main", "--", prefix])
        names = [n for n in t.stdout.splitlines() if n.endswith(".md")] if t.returncode == 0 else []
        if t.returncode:
            warn = (warn + " " if warn else "") + "origin/main unreadable."
        for n in names:
            s = _git(["show", "origin/main:" + n])
            if s.returncode == 0:
                msgs[os.path.basename(n)] = s.stdout
    except subprocess.TimeoutExpired:
        warn = (warn + " " if warn else "") + "reading origin took too long."
    local = os.path.join(REPO, MAILBOXES, identity, "inbox")
    if os.path.isdir(local):
        for n in os.listdir(local):
            if n.endswith(".md") and n not in msgs:
                with open(os.path.join(local, n), encoding="utf-8", errors="replace") as fh:
                    msgs[n] = fh.read()
    return msgs, warn


def load_seen(identity):
    p = os.path.join(_state_dir(), "seen-%s.json" % identity)
    try:
        with open(p, encoding="utf-8") as fh:
            return set(json.load(fh)), p
    except (OSError, ValueError):
        return set(), p


def write_seen(seen, p):
    tmp = p + ".%d.tmp" % os.getpid()
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(sorted(seen), fh, ensure_ascii=False, indent=0)
    os.replace(tmp, p)


def build(identity):
    if not identity:
        return ""
    if not os.path.isdir(os.path.join(REPO, ".git")):
        return "EXCHANGE: repository not found (%s). Set EXCHANGE_REPO." % REPO
    msgs, warn = list_messages(identity)
    seen, p = load_seen(identity)
    new = sorted(n for n in msgs if n not in seen)
    lines = []
    if new:
        lines.append("EXCHANGE: %d NEW message(s) in %s/%s/inbox/:" % (len(new), MAILBOXES, identity))
        for n in new[:MAX_SHOWN]:
            h = _header(msgs[n])
            sender = h.get("sender_conversation_id") or h.get("from") or h.get("sender") or "?"
            lines.append("  - %s | from %s | %s | %s" % (n, sender, h.get("message_type", h.get("type", "?")),
                                                        h.get("subject", "")[:90]))
        if len(new) > MAX_SHOWN:
            lines.append("  ... and %d more." % (len(new) - MAX_SHOWN))
        lines.append("Read each message in full before answering.")
        if not os.environ.get("INBOX_READ_ONLY"):     # a check must not "consume" the announcement
            write_seen(seen | set(new), p)
    if warn:
        lines.append("EXCHANGE (warning): " + warn)
    return "\n".join(lines)


def witness():
    """4 cases on a throw-away repository: new one announced; announced once only; a message present
    only on origin (never merged) is seen; without an identity, silence."""
    global REPO
    ok = 0
    with tempfile.TemporaryDirectory() as t:
        bare, a, b = (os.path.join(t, x) for x in ("bare.git", "a", "b"))
        run = lambda *c, cwd=t: subprocess.run(list(c), cwd=cwd, capture_output=True, text=True)
        run("git", "init", "-q", "--bare", "-b", "main", bare)
        for d in (a, b):
            run("git", "clone", "-q", bare, d)
            run("git", "config", "user.email", "t@t", cwd=d)
            run("git", "config", "user.name", "t", cwd=d)
        os.environ["LOCALAPPDATA"] = os.path.join(t, "state")
        ident = "conv-test-001"
        box = os.path.join(b, MAILBOXES, ident, "inbox")
        os.makedirs(box)
        with open(os.path.join(box, "m1.md"), "w", encoding="utf-8") as fh:
            fh.write("---\nsender_conversation_id: conv-x\nmessage_type: REQUEST\nsubject: witness one\n---\nbody\n")
        run("git", "add", "-A", cwd=b); run("git", "commit", "-qm", "m1", cwd=b); run("git", "push", "-q", "origin", "HEAD:main", cwd=b)
        REPO = a
        m = build(ident)
        c1 = "m1.md" in m and "witness one" in m and "from conv-x | REQUEST" in m
        m2 = build(ident)
        c2 = "m1.md" not in m2
        with open(os.path.join(box, "m2.md"), "w", encoding="utf-8") as fh:
            fh.write("---\nfrom: conv-y\ntype: ACK\nsubject: witness two\n---\n")
        run("git", "add", "-A", cwd=b); run("git", "commit", "-qm", "m2", cwd=b); run("git", "push", "-q", "origin", "HEAD:main", cwd=b)
        m3 = build(ident)       # a never merged: m2 exists only on origin
        c3 = "m2.md" in m3 and not os.path.exists(os.path.join(a, MAILBOXES, ident, "inbox", "m2.md"))
        c4 = build("") == ""
        for name, c in (("a new message is announced", c1), ("announced once only", c2),
                        ("a message present only on origin is seen", c3), ("without an identity: silence", c4)):
            print("  %s  %s" % ("ok  " if c else "FAIL", name))
            ok += c
    print("witness %d/4" % ok)
    return 0 if ok == 4 else 1


if __name__ == "__main__":
    if "--witness" in sys.argv:
        sys.exit(witness())
    try:
        out = build(IDENTITY)
    except Exception as e:  # a hook must never block the session; it states its own failure
        out = "EXCHANGE (hook failure): %s: %s" % (type(e).__name__, e)
    if out:
        print(out)
    sys.exit(0)
