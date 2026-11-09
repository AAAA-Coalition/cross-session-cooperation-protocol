#!/usr/bin/env python3
"""Adds inbox_hook.py as a UserPromptSubmit hook in ~/.claude/settings.json.

Idempotent: a rerun adds nothing. An existing settings.json is kept (backup copy
settings.json.before-inbox-hook the first time); unreadable JSON is NEVER overwritten.
Usage: python install_hook.py <python.exe> <inbox_hook.py> [--check]
Exit: 0 installed (or already installed); 1 not installed (--check); 2 settings.json unreadable.
"""
import json
import os
import shutil
import sys


def command(py, script):
    return '"%s" -I -B "%s"' % (py, script)


def installed(d, cmd):
    for block in d.get("hooks", {}).get("UserPromptSubmit", []):
        for h in block.get("hooks", []):
            if h.get("command") == cmd:
                return True
    return False


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    py, script = argv[1], argv[2]
    check = "--check" in argv
    path = os.path.join(os.path.expanduser("~"), ".claude", "settings.json")
    cmd = command(py, script)
    d = {}
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8-sig") as fh:
                d = json.load(fh)
        except ValueError as e:
            print("RED settings.json unreadable, left untouched: %s" % e)
            return 2
    if installed(d, cmd):
        print("GREEN hook already installed")
        return 0
    if check:
        print("RED hook not installed")
        return 1
    if os.path.exists(path) and not os.path.exists(path + ".before-inbox-hook"):
        shutil.copy2(path, path + ".before-inbox-hook")
    d.setdefault("hooks", {}).setdefault("UserPromptSubmit", []).append(
        {"hooks": [{"type": "command", "command": cmd, "timeout": 30}]})
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(d, fh, indent=2, ensure_ascii=False)
    os.replace(tmp, path)
    print("GREEN hook installed in %s" % path)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
