#!/usr/bin/env python3
"""Local witnesses of the partner-onboarding kit: everything that can run without a VPS or a GitHub
account. Needs git and bash on the PATH (Git Bash on Windows). Python 3.8+, standard library only.

    python tests/test_all.py

The VPS phase 2 has its own bench (vps/test_phase2.sh, docker). The PowerShell installer and the
gestures are only parsed here, not run (they change a Windows machine).
Each guard below is also tested by planting the defect it exists to catch.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASH = shutil.which("bash")
FAILS = []


def check(name, cond):
    print("  %s  %s" % ("ok  " if cond else "FAIL", name))
    if not cond:
        FAILS.append(name)


def run(cmd, cwd=None, env=None, timeout=120):
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout)


def git(cwd, *a):
    return run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd)


def py(script, *a, env=None):
    return run([sys.executable, "-I", "-B", os.path.join(KIT, script), *a], env=env)


def guard_script():
    """The shell of the guard, taken from the workflow itself: the test runs what GitHub runs."""
    text = open(os.path.join(KIT, "exchange-template", ".github", "workflows", "guard.yml"), encoding="utf-8").read()
    body = text.split("run: |", 1)[1]
    lines = [l[10:] if l.startswith(" " * 10) else l.strip() for l in body.splitlines()]
    return "\n".join(lines).strip() + "\n"


def guard_on(folder):
    git(folder, "init", "-q", "-b", "main")
    git(folder, "add", "-A")
    p = os.path.join(folder, ".guard.sh")
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(guard_script())
    r = run([BASH, p], cwd=folder)
    os.remove(p)
    return r.returncode, r.stdout + r.stderr


def fresh_template(t, name):
    d = os.path.join(t, name)
    shutil.copytree(os.path.join(KIT, "exchange-template"), d)
    return d


print("== postman (pc/postman.py --witness)")
r = py("pc/postman.py", "--witness")
check("postman witness 5/5", r.returncode == 0 and "witness 5/5" in r.stdout)

print("== inbox hook (pc/inbox_hook.py --witness)")
r = py("pc/inbox_hook.py", "--witness")
check("inbox hook witness 4/4", r.returncode == 0 and "witness 4/4" in r.stdout)

print("== hook installer (pc/install_hook.py), in a throw-away home")
with tempfile.TemporaryDirectory() as home:
    env = dict(os.environ, HOME=home, USERPROFILE=home)
    settings = os.path.join(home, ".claude", "settings.json")
    os.makedirs(os.path.dirname(settings))
    with open(settings, "w", encoding="utf-8") as fh:
        json.dump({"model": "keep-me"}, fh)
    r1 = py("pc/install_hook.py", "PY", "HOOK", env=env)
    r2 = py("pc/install_hook.py", "PY", "HOOK", env=env)
    d = json.load(open(settings, encoding="utf-8"))
    n = len(d["hooks"]["UserPromptSubmit"])
    check("installed once, rerun adds nothing, other settings kept, backup made",
          r1.returncode == 0 and r2.returncode == 0 and n == 1 and d.get("model") == "keep-me"
          and os.path.exists(settings + ".before-inbox-hook"))
    check("--check: GREEN when installed", py("pc/install_hook.py", "PY", "HOOK", "--check", env=env).returncode == 0)
    check("--check: RED (1) for another command", py("pc/install_hook.py", "PY", "OTHER", "--check", env=env).returncode == 1)
    with open(settings, "w", encoding="utf-8") as fh:
        fh.write("{ not json")
    r = py("pc/install_hook.py", "PY", "HOOK", env=env)
    check("unreadable settings.json: exit 2, file left untouched",
          r.returncode == 2 and open(settings, encoding="utf-8").read() == "{ not json")

print("== exchange guard (the run block of exchange-template/.github/workflows/guard.yml)")
if not BASH:
    check("bash available for the guard and relay tests", False)
else:
    with tempfile.TemporaryDirectory() as t:
        rc, out = guard_on(fresh_template(t, "clean"))
        check("the empty template passes the guard", rc == 0)
        d = fresh_template(t, "db")
        open(os.path.join(d, "mailboxes", "contacts.db"), "wb").write(b"x")
        rc, out = guard_on(d)
        check("planted data file (.db) -> refused", rc == 1 and "NOT ALLOWED HERE" in out)
        d = fresh_template(t, "secret")
        p = os.path.join(d, "mailboxes", "conv-partner-architect-001", "inbox", "m.md")
        open(p, "w").write("token " + "gh" + "p_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8" + "\n")
        rc, out = guard_on(d)
        check("planted secret shape in a message -> refused", rc == 1 and "SECRET-SHAPED" in out)
        d = fresh_template(t, "ip")
        p = os.path.join(d, "mailboxes", "conv-owner-architect-001", "inbox", "m.md")
        open(p, "w").write("the server is 203.0.113.9\n")
        rc, out = guard_on(d)
        check("planted IPv4 address in a message -> refused", rc == 1 and "IPv4" in out)
        d = fresh_template(t, "verdict")
        open(os.path.join(d, "verdicts", "conv-node.json"), "w").write('{"load_1min": 0.25, "version": "1.94.1"}\n')
        rc, out = guard_on(d)
        check("a verdict with decimals and a version number is accepted (no false IPv4)", rc == 0)

    print("== staged exchange repository (tools/create_exchange_repo.sh --stage) passes the guard")
    with tempfile.TemporaryDirectory() as t:
        stage = os.path.join(t, "stage")
        r = run([BASH, os.path.join(KIT, "tools", "create_exchange_repo.sh"), "--stage",
                 os.path.join(KIT, "partner.example.json"), stage])
        files = r.stdout.split()
        check("stage built: two mailboxes, setup/ with installer, postman and partner.json",
              r.returncode == 0 and "./mailboxes/conv-partner-architect-001/inbox/.gitkeep" in files
              and "./setup/install_pc.ps1" in files and "./setup/postman.py" in files
              and "./setup/partner.json" in files and "./setup/gestures/2_GitHub_steps.ps1" in files)
        rc, out = guard_on(stage) if os.path.isdir(stage) else (99, "not staged")
        check("the staged repository (partner.json with the server IP in setup/) passes the guard", rc == 0)

    print("== relay (relay/relay_exchange.sh) against a local bare repository")
    with tempfile.TemporaryDirectory() as t:
        bare, work, dest, state = (os.path.join(t, x) for x in ("x.git", "w", "dest", "state"))
        git(t, "init", "-q", "--bare", "-b", "main", bare)
        git(t, "clone", "-q", bare, work)
        box = os.path.join(work, "mailboxes", "conv-owner-architect-001", "inbox")
        os.makedirs(box)
        open(os.path.join(box, "m1.md"), "w").write("hello\n")
        git(work, "add", "-A"); git(work, "commit", "-qm", "m1"); git(work, "push", "-q", "origin", "HEAD:main")
        env = dict(os.environ, RELAY_REPO=bare.replace("\\", "/"), RELAY_INBOX="mailboxes/conv-owner-architect-001/inbox",
                   RELAY_DEST=dest.replace("\\", "/"), RELAY_STATE=state.replace("\\", "/"), RELAY_PREFIX="X_")
        relay = os.path.join(KIT, "relay", "relay_exchange.sh")
        r1 = run([BASH, relay], env=env)
        r2 = run([BASH, relay], env=env)
        check("a new message is relayed once, then not again",
              r1.returncode == 0 and os.path.exists(os.path.join(dest, "X_m1.md")) and "new: 0" in r2.stdout)
        open(os.path.join(box, "m2.md"), "w").write("second\n")
        git(work, "add", "-A"); git(work, "commit", "-qm", "m2"); git(work, "push", "-q", "origin", "HEAD:main")
        r3 = run([BASH, relay], env=dict(env, RELAY_DELIVER="false"))
        check("delivery fails -> exit 1, copy removed, not marked seen",
              r3.returncode == 1 and not os.path.exists(os.path.join(dest, "X_m2.md"))
              and "m2.md" not in open(os.path.join(state, "seen.txt")).read())
        r4 = run([BASH, relay], env=dict(env, RELAY_DELIVER="true"))
        check("next run with a working delivery -> relayed", r4.returncode == 0 and os.path.exists(os.path.join(dest, "X_m2.md")))
        r5 = run([BASH, relay], env=dict(env, RELAY_REPO=os.path.join(t, "absent.git").replace("\\", "/"),
                                         RELAY_STATE=os.path.join(t, "state2").replace("\\", "/")))
        check("unreadable exchange repository -> exit 2 (not 'nothing new')", r5.returncode == 2)

print("== backup (pc/backup_batches.py): the two refusals")
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(KIT, "pc"))
import backup_batches as bb  # noqa: E402
check("unknown free space (-1) is never an authorisation", bb.space_decision(-1, 1, 0) is False)
check("a batch that would go below the reserve is refused", bb.space_decision(100, 60, 50) is False
      and bb.space_decision(100, 40, 50) is True)
with tempfile.TemporaryDirectory() as t:
    p = os.path.join(t, "b.json")
    json.dump({"host": "h", "batch_dir": t, "profiles": {"x": {"source": "%NOT_A_VARIABLE_XYZ%\\d",
               "manifest": t, "log": t, "remote": "/r"}}}, open(p, "w"))
    try:
        bb.load_config(p)
        refused = False
    except SystemExit as e:
        refused = "not expanded" in str(e)
    check("a path with an unexpanded variable is refused (not silently backed up as nothing)", refused)

print("")
print("TOTAL: %d failure(s)" % len(FAILS))
sys.exit(1 if FAILS else 0)
