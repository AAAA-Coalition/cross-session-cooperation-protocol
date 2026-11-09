#!/usr/bin/env python3
"""Hourly health verdict of THIS node, published into the exchange repository.

Installed by install_phase2.sh and run by the <sys>-verdict timer.

Writes ONE file (VERDICT_FILE, under verdicts/, .json: the only shape the exchange guard
accepts there), commits that path ONLY (never `git add -A`), pushes, then READS IT BACK on
origin/main: "published" means "the same blob is on origin/main", never "the push command
returned 0". Refuses to publish if the text contains an IPv4 address or a secret-shaped value.
The clone (VERDICT_CLONE) is dedicated to this publisher: it is reset to origin/main each run.

Environment: VERDICT_CLONE, VERDICT_FILE (required); NODE_CONF, GATEWAY_URL, WATCHED_UNITS (optional).
Exit: 0 published and read back; 1 refused, or not delivered; 2 could not measure.
"""
import datetime
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.request

CLONE = os.environ["VERDICT_CLONE"]
REL = os.environ["VERDICT_FILE"]
CONF = os.environ.get("NODE_CONF", "")
GATEWAY = os.environ.get("GATEWAY_URL", "")
UNITS = os.environ.get("WATCHED_UNITS", "").split()
IPV4 = re.compile(r"(?<![0-9.])(?:[0-9]{1,3}\.){3}[0-9]{1,3}(?![0-9.])")
# Same pattern as the exchange repository's guard (.github/workflows/guard.yml).
SECRET = re.compile(r"(sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}"
                    r"|[0-9]{8,10}:AA[A-Za-z0-9_-]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY)")


def git(*a):
    return subprocess.run(["git", "-C", CLONE, *a], capture_output=True, text=True, timeout=180)


def run(*a):
    try:
        return subprocess.run(list(a), capture_output=True, text=True, timeout=30).stdout
    except Exception:
        return ""


def conf():
    d = {}
    try:
        for line in open(CONF, encoding="utf-8"):
            m = re.match(r'^([A-Z_]+)="?([^"]*)"?\s*$', line.strip())
            if m:
                d[m.group(1)] = m.group(2)
    except OSError:
        pass
    return d


def verdict():
    c = conf()
    node = c.get("NODE_NAME") or "unknown"
    du = shutil.disk_usage("/")
    disk = round(100 * du.used / du.total)
    mem = {}
    for line in open("/proc/meminfo"):
        k, v = line.split(":", 1)
        mem[k] = int(v.split()[0])
    mem_free = round(100 * mem.get("MemAvailable", 0) / max(mem.get("MemTotal", 1), 1))
    failed = sorted(l.split()[0] for l in run("systemctl", "list-units", "--state=failed", "--plain",
                                                  "--no-legend", "--no-pager").splitlines() if l.strip())
    units = {}
    for u in UNITS:
        p = dict(l.split("=", 1) for l in run("systemctl", "show", "-p", "LoadState", "-p", "ActiveState",
                                               "-p", "Result", u).splitlines() if "=" in l)
        units[u] = {"load": p.get("LoadState", "?"), "active": p.get("ActiveState", "?"), "result": p.get("Result", "?")}
    gw = None
    if GATEWAY:
        try:
            gw = urllib.request.urlopen(GATEWAY + "/health/liveliness", timeout=5).status == 200
        except Exception:
            gw = False
    reasons = []
    if failed:
        reasons.append("%d failed unit(s): %s" % (len(failed), ", ".join(failed[:10])))
    if disk >= 90:
        reasons.append("root disk %d%% full" % disk)
    if mem_free < 5:
        reasons.append("only %d%% memory available" % mem_free)
    # `systemctl show` answers "success" for a unit that does not exist: LoadState is what tells.
    reasons += ["unit %s not loaded" % u for u, s in units.items() if s["load"] != "loaded"]
    if gw is False:
        reasons.append("gateway does not answer")
    return node, {
        "node": node,
        "host": c.get("NODE_HOST") or socket.gethostname(),
        "emitted_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "period_min": 60,
        "silent_after_min": 180,
        "state": "RED" if reasons else "GREEN",
        "reasons": reasons,
        "checks": {
            "root_disk_used_pct": disk,
            "memory_available_pct": mem_free,
            "load_1min": round(os.getloadavg()[0], 2),
            "cpus": os.cpu_count(),
            "uptime_h": round(float(open("/proc/uptime").read().split()[0]) / 3600, 1),
            "failed_units": failed,
            "units": units,
            "gateway_alive": gw,
        },
    }


def main():
    if not re.fullmatch(r"verdicts/[A-Za-z0-9._-]+\.json", REL):
        print("NOT MEASURED: %s is not verdicts/<name>.json, the exchange guard would refuse it" % REL)
        return 2
    path = os.path.join(CLONE, REL)
    for attempt in (1, 2, 3):
        if git("fetch", "-q", "origin", "main").returncode:
            print("NOT MEASURED: cannot fetch origin main from %s (network or key)" % CLONE)
            return 2
        git("checkout", "-q", "-B", "main", "origin/main")
        git("reset", "-q", "--hard", "origin/main")
        node, doc = verdict()
        text = json.dumps(doc, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
        m = IPV4.search(text)
        if m:
            line = text.count("\n", 0, m.start()) + 1
            print("REFUSED: the verdict contains an IPv4 address (line %d), nothing published" % line)
            return 1
        if SECRET.search(text):
            print("REFUSED: the verdict contains a secret-shaped value, nothing published")
            return 1
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        git("add", "--", REL)
        # No personal address in the history: the author is the node, on a reserved domain (RFC 2606).
        c = git("-c", "user.name=node %s" % node, "-c", "user.email=%s@node.invalid" % node,
                "commit", "-q", "-m", "verdict of node %s" % node, "--", REL)
        if c.returncode:
            print("FAILED: commit refused: %s" % (c.stderr or c.stdout).strip()[-200:])
            return 1
        touched = git("diff", "--name-only", "origin/main", "HEAD").stdout.split()
        if touched != [REL]:
            print("REFUSED: the commit would touch %s, not only %s" % (touched, REL))
            return 1
        if git("push", "-q", "origin", "HEAD:main").returncode == 0:
            break
        time.sleep(5 * attempt)
    else:
        print("FAILED: push refused 3 times")
        return 1
    if git("fetch", "-q", "origin", "main").returncode:
        print("NOT MEASURED: pushed, but cannot read origin main back")
        return 2
    remote = git("rev-parse", "origin/main:" + REL).stdout.strip()
    local = git("hash-object", path).stdout.strip()
    if remote and remote == local:
        print("published and read back on origin/main: %s (%s, state %s)" % (REL, remote[:10], doc["state"]))
        return 0
    print("FAILED: origin/main does not hold the verdict just written")
    return 1


if __name__ == "__main__":
    sys.exit(main())
