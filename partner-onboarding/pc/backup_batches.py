# -*- coding: utf-8 -*-
"""Incremental PC -> server backup, IN BATCHES (Windows, Python 3.10+, OpenSSH's ssh and scp).

Why batches: under an antivirus, starting a process costs 2 to 15 s; three processes per file
(mkdir, scp, stat) made the backup time out. Here, one tar archive per batch (at most 200 MB or
400 files), sent with one scp, extracted and MEASURED on the server: a file is marked as backed
up only after its remote size has been checked.
Files that only grow (.log, .jsonl) send only their new tail.
The manifest is written after EACH batch: an interruption does not restart everything.
At start, it WAITS for the network (up to 5 min): the PC wakes up before its network does.

Configuration: backup.json beside the script (example: backup.example.json), or --config.
Usage        : python backup_batches.py --profile documents
Exit         : 0 everything sent and checked; 1 at least one failure; 2 server unreachable (nothing
               consumed); 3 SPACE STOP: the next batch would bring the server below free_reserve_gb
               (20 GB by default), or the free space is unreadable. Files leave smallest first.
Restore      : scp <host>:<remote>/<path> <destination>, then compare the size.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile
import time
from datetime import datetime
from pathlib import Path

# ---- CONFIGURATION ---------------------------------------------------------------
# Everything comes from backup.json. Windows variables (%USERPROFILE%, %LOCALAPPDATA%) and ~
# are EXPANDED: a path that still holds a % or a $ is refused, instead of silently backing up
# a folder that does not exist.

PROFILE_KEYS = ("source", "manifest", "log", "remote")


def _path(v: str, key: str) -> Path:
    p = os.path.expanduser(os.path.expandvars(v))
    if "%" in p or "$" in p:
        raise SystemExit("CONFIG: variable not expanded in %s: %r" % (key, v))
    return Path(p)


def load_config(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        c = json.load(f)
    for key in ("host", "batch_dir", "profiles"):
        if key not in c:
            raise SystemExit("CONFIG: missing key: %s" % key)
    profiles = {}
    for name, p in c["profiles"].items():
        missing = [k for k in PROFILE_KEYS if k not in p]
        if missing:
            raise SystemExit("CONFIG: profile %s, missing key(s): %s" % (name, ", ".join(missing)))
        profiles[name] = {"source": _path(p["source"], name + ".source"),
                          "manifest": _path(p["manifest"], name + ".manifest"),
                          "log": _path(p["log"], name + ".log"),
                          "remote": p["remote"],
                          # extensions never sent (e.g. videos), compared in lower case
                          "exclude": {("." + e.lower().lstrip(".")) for e in p.get("exclude_extensions", [])}}
    return {"host": c["host"], "batch_dir": _path(c["batch_dir"], "batch_dir"),
            "profiles": profiles, "free_reserve_gb": c.get("free_reserve_gb", 20)}


PROFILES = {}
SOURCE_ROOT = MANIFEST_PATH = LOG_PATH = None
BATCH_DIR = None
REMOTE_HOST = None
REMOTE_ROOT = None
REMOTE_TMP = "/tmp/pc-backup-batch.tar.gz"

# ---------------------------------------------------------------- INCREMENTAL
# Extensions treated as append-only: they only grow.
APPEND_ONLY_SUFFIXES = (".jsonl", ".log", ".ndjson")
# Size of the prefix that is fingerprinted. 4 MB is enough to tell two different files apart and
# reads in a fraction of a second, where hashing a 900 MB file at every run would cost more than
# the transfer we are trying to avoid.
PREFIX_BYTES = 4 * 1024 * 1024
# Beyond this share of the file, sending only the tail gains nothing.
MAX_SLICE_SHARE = 0.60
PLAN_NAME = ".backup-plan.json"
SLICE_SUFFIX = ".backup-slice"


SSH_OPTS = ["-o", "BatchMode=yes", "-o", "ConnectTimeout=20",
            "-o", "ServerAliveInterval=15", "-o", "ServerAliveCountMax=3"]

MAX_BATCH_BYTES = 200 * 1024 * 1024   # 200 MB: a failed batch does not cost everything
MAX_BATCH_FILES = 400
FLOOR_RATE_BPS = 150 * 1024            # measured on a real link: about 193 KB/s
MARGIN_SECONDS = 180                   # process start-up included, generous on purpose
CEILING_SECONDS = 5400


def log(msg: str) -> None:
    line = "%s %s" % (datetime.now().isoformat(), msg)
    print(line, flush=True)
    with io.open(LOG_PATH, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def locked(path: Path) -> bool:
    """A file being written cannot be backed up safely."""
    try:
        with io.open(path, "rb"):
            return False
    except OSError:
        return True


def load_manifest() -> dict:
    if MANIFEST_PATH.exists():
        return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    return {}


def write_manifest(m: dict) -> None:
    tmp = MANIFEST_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, MANIFEST_PATH)  # atomic replacement


def to_send(manifest: dict) -> tuple[list[tuple[Path, str, int]], int]:
    pending, n_locked = [], 0
    for path in SOURCE_ROOT.rglob("*"):
        if not path.is_file():
            continue
        if path.suffix.lower() in EXCLUDE:
            continue
        rel = str(path.relative_to(SOURCE_ROOT))
        try:
            st = path.stat()
        except OSError:
            continue
        known = manifest.get(rel)
        if known and known[0] == st.st_size and known[1] == int(st.st_mtime):
            continue
        if locked(path):
            n_locked += 1
            continue
        pending.append((path, rel, st.st_size))
    # SMALLEST first: many files protected quickly, and a large zip never makes the rest wait.
    pending.sort(key=lambda x: x[2])
    return pending, n_locked


EXCLUDE = set()                  # extensions excluded for the current profile (config: exclude_extensions)
FREE_RESERVE = 20 * 1024 ** 3    # server: never go below 20 GB free (config: free_reserve_gb)


def space_decision(free: int, batch: int, reserve: int) -> bool:
    """True if `batch` bytes can be sent while keeping at least `reserve` bytes free.
    An unknown free space (-1) is NEVER an authorisation."""
    return free >= 0 and free - batch >= reserve


def remote_free() -> int:
    """Free bytes on the file system of the remote folder; -1 if unreadable."""
    r = subprocess.run(["ssh", *SSH_OPTS, REMOTE_HOST,
                        "mkdir -p '%s' && df -B1 --output=avail '%s' | tail -1" % (REMOTE_ROOT, REMOTE_ROOT)],
                       capture_output=True, text=True, timeout=60)
    s = (r.stdout or "").strip()
    return int(s) if r.returncode == 0 and s.isdigit() else -1


def split_batches(pending):
    batch, size = [], 0
    for item in pending:
        if batch and (size + item[2] > MAX_BATCH_BYTES or len(batch) >= MAX_BATCH_FILES):
            yield batch
            batch, size = [], 0
        batch.append(item)
        size += item[2]
    if batch:
        yield batch


def prefix_fingerprint(path: Path, size: int) -> str:
    """sha256 of the first PREFIX_BYTES bytes. Proves the file was not rewritten."""
    h = hashlib.sha256()
    left = min(size, PREFIX_BYTES)
    with io.open(path, "rb") as fh:
        while left > 0:
            block = fh.read(min(1024 * 1024, left))
            if not block:
                break
            h.update(block)
            left -= len(block)
    return h.hexdigest()


def cut_last_line(path: Path, start: int, end: int) -> int:
    """Last newline in [start, end[. Returns start if none.

    The remote file must always end on a COMPLETE line: a JSONL line cut in two would make the
    file unreadable for any line reader, and the next run would append the rest of that line
    after it, producing a file that looks valid but is wrong.
    """
    if end <= start:
        return start
    with io.open(path, "rb") as fh:
        window = min(end - start, 8 * 1024 * 1024)
        fh.seek(end - window)
        block = fh.read(window)
    pos = block.rfind(b"\n")
    return (end - window + pos + 1) if pos >= 0 else start


def classify(path: Path, rel: str, size: int, manifest: dict) -> dict:
    """Decides: incremental slice, or whole file. See the 4 fallbacks."""
    # `path_posix` is computed HERE and never converted back elsewhere: that is what keeps a
    # backslash from travelling through the remote shell, where one was already lost once.
    whole = {"rel": rel, "path_posix": rel.replace("\\", "/"),
             "mode": "whole", "size": size}
    if not rel.lower().endswith(APPEND_ONLY_SUFFIXES):
        return whole
    known = manifest.get(rel)
    if not known or len(known) < 3 or not known[2]:
        return whole                                    # fallback 1
    old_size, _, known_fp = known[0], known[1], known[2]
    if size < old_size:
        return dict(whole, reason="truncated")          # fallback 2
    try:
        current = prefix_fingerprint(path, old_size)
    except OSError:
        return whole
    if current != known_fp:
        return dict(whole, reason="rewritten")          # fallback 3
    cut = cut_last_line(path, old_size, size)
    length = cut - old_size
    if length <= 0:
        return dict(whole, reason="nothing complete to add")
    if size and length > size * MAX_SLICE_SHARE:
        return dict(whole, reason="slice too large")    # fallback 4
    return {"rel": rel, "path_posix": rel.replace("\\", "/"),
            "mode": "slice", "offset": old_size,
            "length": length, "size": cut,
            "fingerprint": known_fp}


def build_archive(plan, batch_by_rel, tar_path: Path) -> None:
    """Archive built by Python: no process started here.

    Two kinds of entries. A WHOLE file is added as it is. A SLICE is added under
    `<rel>.backup-slice` -- a distinct name, otherwise it would overwrite the file it is meant
    to extend.

    The JSON plan travels inside the archive: the server needs no command-line argument, and
    the plan stays attached to the data it describes.
    """
    with tarfile.open(tar_path, "w:gz", compresslevel=6) as tar:
        for entry in plan:
            rel = entry["rel"]
            path = batch_by_rel[rel]
            arc = rel.replace("\\", "/")
            if entry["mode"] == "whole":
                tar.add(path, arcname=arc)
            else:
                with io.open(path, "rb") as fh:
                    fh.seek(entry["offset"])
                    data = fh.read(entry["length"])
                if len(data) != entry["length"]:
                    # The file changed between classification and reading. We do not send a
                    # slice whose length we do not know: adjust, and the server will check.
                    entry["length"] = len(data)
                    entry["size"] = entry["offset"] + len(data)
                info = tarfile.TarInfo(arc + SLICE_SUFFIX)
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
        raw = json.dumps(plan, ensure_ascii=False).encode("utf-8")
        info = tarfile.TarInfo(PLAN_NAME)
        info.size = len(raw)
        tar.addfile(info, io.BytesIO(raw))


def remote_script() -> str:
    """Extracts, appends the slices, and returns the REAL size of each file.

    That size, read back on the remote disk, is what allows writing to the manifest -- not
    tar's exit code, which says nothing about the content.

    TWO GUARDS BEFORE ANY APPEND, and they are the reason this script exists. Before appending
    a slice, it checks that the remote file has EXACTLY the expected size, and that its own
    prefix has the same fingerprint. Without the first, a replayed sending would append the
    slice twice. Without the second, it would extend a file that is no longer the same one.
    A refusal is not an error: it is reported, and the next run sends the whole file.
    """
    return """
set -e
mkdir -p '%(root)s'
cd '%(root)s'
tar -xzf '%(tar)s'
python3 - <<'PYEND'
import hashlib, io, json, os
PREFIX = 4 * 1024 * 1024
plan = json.load(io.open('%(plan)s', encoding='utf-8'))

def fingerprint(path, size):
    h = hashlib.sha256()
    left = min(size, PREFIX)
    with io.open(path, 'rb') as fh:
        while left > 0:
            block = fh.read(min(1024 * 1024, left))
            if not block:
                break
            h.update(block)
            left -= len(block)
    return h.hexdigest()

for e in plan:
    rel = e['path_posix']
    if e['mode'] == 'whole':
        t = os.path.getsize(rel) if os.path.isfile(rel) else None
        print('%%s|%%s' %% (t if t is not None else 'ABSENT', e['rel']))
        continue
    piece = rel + '%(slice)s'
    if not os.path.isfile(rel):
        print('REFUSED-ABSENT|%%s' %% e['rel']); os.path.isfile(piece) and os.remove(piece); continue
    real = os.path.getsize(rel)
    if real != e['offset']:
        print('REFUSED-SIZE-%%d|%%s' %% (real, e['rel'])); os.remove(piece); continue
    if fingerprint(rel, e['offset']) != e['fingerprint']:
        print('REFUSED-FINGERPRINT|%%s' %% e['rel']); os.remove(piece); continue
    with io.open(rel, 'ab') as out, io.open(piece, 'rb') as inp:
        while True:
            block = inp.read(1024 * 1024)
            if not block:
                break
            out.write(block)
    os.remove(piece)
    print('%%s|%%s' %% (os.path.getsize(rel), e['rel']))
PYEND
rm -f '%(tar)s' '%(plan)s'
""" % {"root": REMOTE_ROOT, "tar": REMOTE_TMP, "plan": PLAN_NAME, "slice": SLICE_SUFFIX}


def bounded(cmd, seconds):
    try:
        return subprocess.run(cmd, capture_output=True, timeout=seconds)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(
            cmd, 124, b"", ("TIMEOUT after %ds" % seconds).encode())


def send_batch(batch, number: int, manifest: dict) -> dict:
    """Returns {rel: remote_size_or_None}. Two processes, no more."""
    BATCH_DIR.mkdir(parents=True, exist_ok=True)
    tar_path = BATCH_DIR / ("batch-%03d.tar.gz" % number)
    plan = [classify(c, r, t, manifest) for c, r, t in batch]
    by_rel = {r: c for c, r, _ in batch}
    n_sl = sum(1 for e in plan if e["mode"] == "slice")
    if n_sl:
        saved = sum(e["size"] - e["length"] for e in plan if e["mode"] == "slice")
        log("   batch %d: %d incremental slice(s), %.1f MB avoided"
            % (number, n_sl, saved / 1048576.0))
    for e in plan:
        if e.get("reason"):
            log("   batch %d: %s sent whole (%s)"
                % (number, e["rel"][:60], e["reason"]))
    build_archive(plan, by_rel, tar_path)
    nbytes = tar_path.stat().st_size
    timeout = min(CEILING_SECONDS, MARGIN_SECONDS + nbytes / FLOOR_RATE_BPS)
    log("   batch %d: %d file(s), archive %.1f MB, timeout %ds"
        % (number, len(batch), nbytes / 1048576.0, timeout))

    start = time.time()
    r = bounded(["scp", *SSH_OPTS, str(tar_path), "%s:%s" % (REMOTE_HOST, REMOTE_TMP)], timeout)
    if r.returncode != 0:
        # Log the EXIT CODE and BOTH streams. A 482 MB batch once failed showing "FAILED ()":
        # stderr was empty, and since only stderr was logged, the failure left no usable trace.
        detail = (r.stderr or b"").decode(errors="replace").strip() \
            or (r.stdout or b"").decode(errors="replace").strip() \
            or "no output"
        log("   batch %d: SEND FAILED, code=%s, %.1f MB -- %s"
            % (number, r.returncode, nbytes / 1048576.0, detail[:200]))
        log("   batch %d: archive kept for inspection: %s"
            % (number, tar_path))
        return {}
    log("   batch %d: archive sent in %.0fs" % (number, time.time() - start))
    tar_path.unlink(missing_ok=True)

    r = bounded(["ssh", *SSH_OPTS, REMOTE_HOST, remote_script()], timeout)
    if r.returncode != 0:
        log("   batch %d: EXTRACTION FAILED (%s)"
            % (number, r.stderr.decode(errors="replace").strip()[:160]))
        return {}

    sizes = {}
    for line in r.stdout.decode("utf-8", "replace").splitlines():
        if "|" not in line:
            continue
        val, name = line.split("|", 1)
        key = name.strip().replace("/", "\\")
        if val.isdigit():
            sizes[key] = int(val)
        else:
            # A refusal from the server is not a failure: the guard did its job. It is logged
            # plainly and the file stays out of the manifest, so it leaves WHOLE next run.
            log("   batch %d: %s -- %s" % (number, val, key[:70]))
            sizes[key] = None
    return sizes


def main() -> int:
    global SOURCE_ROOT, MANIFEST_PATH, LOG_PATH, REMOTE_ROOT, REMOTE_TMP
    global PROFILES, BATCH_DIR, REMOTE_HOST, FREE_RESERVE, EXCLUDE
    ap = argparse.ArgumentParser(description="Incremental backup in batches.")
    ap.add_argument("--config", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "backup.json"))
    ap.add_argument("--profile", required=True)
    a = ap.parse_args()
    cfg = load_config(a.config)
    PROFILES, BATCH_DIR, REMOTE_HOST = cfg["profiles"], cfg["batch_dir"], cfg["host"]
    FREE_RESERVE = int(float(cfg.get("free_reserve_gb", 20)) * 1024 ** 3)
    if a.profile not in PROFILES:
        raise SystemExit("unknown profile: %s (known: %s)" % (a.profile, ", ".join(PROFILES)))
    p = PROFILES[a.profile]
    BATCH_DIR.mkdir(parents=True, exist_ok=True)
    p["log"].parent.mkdir(parents=True, exist_ok=True)
    SOURCE_ROOT, MANIFEST_PATH = p["source"], p["manifest"]
    EXCLUDE = p.get("exclude", set())
    LOG_PATH, REMOTE_ROOT = p["log"], p["remote"]
    # One temporary archive per profile: two overlapping backups must not step on each other in /tmp.
    REMOTE_TMP = "/tmp/pc-backup-batch-%s.tar.gz" % a.profile
    log("Start (batch mode, profile %s -> %s)." % (a.profile, REMOTE_ROOT))

    # WAIT FOR THE NETWORK. A daily backup that started in the window right after wake-up, before
    # the network was up, once timed out and then "checked" every file as absent: it burned its
    # only attempt of the day, and nobody saw the folder go unprotected for 36 hours. Now: up to
    # 5 min, one ssh try every 20 s; nothing reachable -> exit 2 (BLIND), manifest untouched,
    # nothing consumed, the next run starts again.
    started = time.time()
    while True:
        r = subprocess.run(["ssh", *SSH_OPTS, REMOTE_HOST, "true"], capture_output=True)
        if r.returncode == 0:
            break
        if time.time() - started >= 300:
            log("BLIND: %s unreachable after 5 min -- manifest untouched, nothing consumed." % REMOTE_HOST)
            return 2
        time.sleep(20)

    manifest = load_manifest()
    pending, n_locked = to_send(manifest)
    log("%d file(s) to send (%d locked, skipped)." % (len(pending), n_locked))
    if not pending:
        log("Nothing to do.")
        return 0

    sent = failures = 0
    for number, batch in enumerate(split_batches(pending), start=1):
        batch_bytes = sum(t for _, _, t in batch)
        free = remote_free()
        if not space_decision(free, batch_bytes, FREE_RESERVE):
            log("SPACE STOP: remote free %s, batch %d of %.1f MB, reserve %.0f GB -- "
                "nothing sent for this batch nor the next ones, manifest untouched."
                % ("unreadable" if free < 0 else "%.1f GB" % (free / 1024 ** 3), number,
                   batch_bytes / 1024 ** 2, FREE_RESERVE / 1024 ** 3))
            write_manifest(manifest)
            log("Done (space stop): %d sent and checked, %d failure(s)." % (sent, failures))
            return 3
        batch_plan = [classify(c, r, t, manifest) for c, r, t in batch]
        expected = {e["rel"]: e.get("size", 0) for e in batch_plan}
        sizes = send_batch(batch, number, manifest)
        for path, rel, local_size in batch:
            remote = sizes.get(rel)
            exp = expected.get(rel, local_size)
            if remote == exp:
                # Checked BEFORE being marked. Never the other way round.
                # The prefix fingerprint is the third element: without it, the next run could not
                # prove the file was extended and not rewritten, and would send it whole again.
                try:
                    fp = prefix_fingerprint(path, exp)
                except OSError:
                    fp = None
                manifest[rel] = [exp, int(path.stat().st_mtime), fp]
                sent += 1
            else:
                failures += 1
                if failures <= 10:
                    log("   FAILED %s: remote=%r expected=%r local=%d"
                        % (rel, remote, expected.get(rel), local_size))
        write_manifest(manifest)  # after EACH batch, not at the end

    log("Done: %d sent and checked, %d failure(s)." % (sent, failures))
    return 1 if failures else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001
        log("CRASH: %s: %s" % (type(exc).__name__, exc))
        raise
