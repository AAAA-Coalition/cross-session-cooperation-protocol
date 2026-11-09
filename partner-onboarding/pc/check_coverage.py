#!/usr/bin/env python3
"""REAL coverage of a PC -> server backup: local files against remote files.

Usage: python check_coverage.py --profile documents [--config backup.json]
Reads the SAME configuration as backup_batches.py (host, source folder, remote folder).

Exit: 0 everything is up to date remotely; 1 files are missing or behind;
      3 INSTRUMENT FAILURE (empty remote inventory, or no local file).

Two guards, from real mistakes: an empty remote inventory or zero local files are NEVER
results. A wrong path returns zero files without any error; reading that as "perfect
coverage" would be false. The script then exits as a failure.
Remote output is read as UTF-8 (errors="replace"): Windows' local encoding fails on the
accented names of a Linux machine.
"""
import argparse
import importlib.util
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def load_config(path):
    sys.dont_write_bytecode = True      # no __pycache__ in the kit folder
    spec = importlib.util.spec_from_file_location("backup_batches", os.path.join(HERE, "backup_batches.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.load_config(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=os.path.join(HERE, "backup.json"))
    ap.add_argument("--profile", required=True)
    a = ap.parse_args()
    cfg = load_config(a.config)
    if a.profile not in cfg["profiles"]:
        sys.exit("unknown profile: %s (known: %s)" % (a.profile, ", ".join(cfg["profiles"])))
    p = cfg["profiles"][a.profile]
    local, remote, host = str(p["source"]), p["remote"], cfg["host"]

    out = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", host,
                          "cd %s && find . -type f -printf '%%s\\t%%P\\n'" % remote],
                         capture_output=True, encoding="utf-8", errors="replace", timeout=240)
    rem = {}
    for line in out.stdout.splitlines():
        b = line.split("\t", 1)
        if len(b) == 2 and b[0].isdigit():
            rem[b[1]] = int(b[0])
    if not rem:
        print("INSTRUMENT FAILURE: remote inventory EMPTY (%s:%s). That is not \"nothing remote\".\n"
              "ssh stderr: %s" % (host, remote, out.stderr.strip()[:300]))
        return 3

    total = up_to_date = behind = absent = missing_bytes = 0
    absents = []
    for root, _, files in os.walk(local):
        for name in files:
            if os.path.splitext(name)[1].lower() in p.get("exclude", set()):
                continue        # excluded by the configuration: neither expected nor missing
            path = os.path.join(root, name)
            rel = os.path.relpath(path, local).replace("\\", "/")
            try:
                nl = os.path.getsize(path)
            except OSError:
                continue
            total += 1
            nr = rem.get(rel)
            if nr is None:
                absent += 1
                missing_bytes += nl
                absents.append((nl, rel))
            elif nr >= nl:
                up_to_date += 1
            else:
                behind += 1
                missing_bytes += nl - nr
    if total == 0:
        print("INSTRUMENT FAILURE: no local file under %s: that is a wrong path." % local)
        return 3

    print("profile              : %s (%s -> %s:%s)" % (a.profile, local, host, remote))
    print("local files          : %d" % total)
    print("  up to date remotely: %d  (%.1f %%)" % (up_to_date, 100.0 * up_to_date / total))
    print("  behind             : %d" % behind)
    print("  ABSENT remotely    : %d" % absent)
    print("missing bytes        : %d  (%.1f MB)" % (missing_bytes, missing_bytes / 1048576.0))
    for n, r in sorted(absents, reverse=True)[:12]:
        print("  absent %12d  %s" % (n, r))
    return 0 if (behind == 0 and absent == 0) else 1


if __name__ == "__main__":
    sys.exit(main())
