#!/usr/bin/env python3
"""push.py -- commit and push ONLY the named files, without touching the
working tree or the shared index.

Several sessions often write the same repository. The usual `add -A`,
`pull --rebase`, `push` assumes the tree belongs to you: it sweeps other
people's work into your commit, or overwrites a file someone else changed
after you read it. This tool instead:

  1. freezes the content of each named file now (hash-object);
  2. fetches the remote branch and checks that the commit you read the files
     on (--read-on, default HEAD) is an ancestor of the remote tip, and that
     no named file changed upstream since that commit;
  3. builds a commit on top of the remote tip in a TEMPORARY index, with your
     files and nothing else;
  4. pushes it (retrying on a race, re-running every check);
  5. re-reads the remote ref and checks that the commit is really there.

A file named but absent from disk is accepted only as half of a MOVE: its
exact content must be published at another named path in the same push
(this is what archive.py produces). A plain deletion is refused.

The commit message is read from standard input, so no shell layer can
mangle backticks or quotes.

Exit codes: 0 pushed and verified (or nothing to push), 2 usage error,
3 refused by a guard, 5 git failure, 7 too many races, 8 remote check failed.
"""
from __future__ import annotations

import argparse
import os
import random
import subprocess
import sys
import time

os.environ.setdefault("GIT_TERMINAL_PROMPT", "0")
os.environ.setdefault("GCM_INTERACTIVE", "never")
ZERO = "0" * 40


def git(root, *args, data=None, env=None):
    """(code, stdout, stderr). stdout is never mixed with warnings."""
    p = subprocess.run(["git", "-C", root] + list(args), input=data, capture_output=True,
                       env=dict(os.environ, **(env or {})))
    return (p.returncode, p.stdout.decode("utf-8", "replace").strip(),
            p.stderr.decode("utf-8", "replace").strip())


def entries_at(root, rev, paths):
    """{path: (mode, blob) or None} at a revision."""
    out = {p: None for p in paths}
    paths = list(paths)
    for i in range(0, len(paths), 200):
        code, text, err = git(root, "ls-tree", "-z", rev, "--", *paths[i:i + 200])
        if code:
            raise RuntimeError("ls-tree %s: %s" % (rev, err))
        for rec in text.split("\0"):
            if not rec:
                continue
            meta, path = rec.split("\t", 1)
            mode, kind, sha = meta.split()
            if kind == "blob" and path in out:
                out[path] = (mode, sha)
    return out


def is_ancestor(root, a, b):
    return git(root, "merge-base", "--is-ancestor", a, b)[0] == 0


def refuse(msg, code=3):
    print("REFUSED: " + msg, file=sys.stderr)
    return code


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Commit and push only the named files; message on stdin.")
    ap.add_argument("files", nargs="+", help="files to publish, each named explicitly")
    ap.add_argument("--root", default=".", help="repository root (default: current directory)")
    ap.add_argument("--remote", default="origin")
    ap.add_argument("--branch", default="main")
    ap.add_argument("--read-on", default="HEAD",
                    help="commit on which you read these files (default: HEAD)")
    ap.add_argument("--new-only", action="store_true",
                    help="refuse any file that already exists on the remote (C2C messages)")
    ap.add_argument("--retries", type=int, default=5)
    a = ap.parse_args(argv)

    root = os.path.abspath(a.root)
    if git(root, "rev-parse", "--git-dir")[0]:
        return refuse("%s is not a git repository" % root, 2)
    code, read_on, _ = git(root, "rev-parse", "--verify", a.read_on + "^{commit}")
    if code:
        return refuse("--read-on %s is not a commit" % a.read_on, 2)  # frozen as a SHA here

    present, removed = [], []
    for f in a.files:
        if any(c in f for c in "*?["):
            return refuse("%s is a pattern: name each file" % f)
        full = f if os.path.isabs(f) else os.path.join(root, f)
        rel = os.path.relpath(os.path.abspath(full), root).replace("\\", "/")
        if rel == "." or rel.startswith("../") or rel == "..":
            return refuse("%s is outside the repository or is its root" % f)
        if os.path.isdir(full):
            return refuse("%s is a directory: name each file" % f)
        (present if os.path.isfile(full) else removed).append(rel)
    if a.new_only and removed:
        return refuse("--new-only allows neither deletion nor move: %s" % ", ".join(removed))

    message = sys.stdin.read().strip()
    if not message:
        return refuse("empty commit message (expected on stdin)", 2)

    # freeze content now; another writer may change the file in ten seconds
    mine = {}
    if present:
        code, out, err = git(root, "hash-object", "-w", "--stdin-paths",
                             data="".join(p + "\n" for p in present).encode("utf-8"))
        ids = out.split()
        if code or len(ids) != len(present):
            return refuse("hash-object failed: %s" % err[-300:], 5)
        mine = dict(zip(present, ids))
    my_blobs = set(mine.values())

    remote_ref = "refs/remotes/%s/%s" % (a.remote, a.branch)
    commit = None
    for attempt in range(1, a.retries + 1):
        if attempt > 1:
            time.sleep(min(10.0, attempt * random.uniform(0.3, 1.0)))
        code, _, err = git(root, "fetch", "-q", a.remote,
                           "+refs/heads/%s:%s" % (a.branch, remote_ref))
        if code:
            return refuse("fetch failed: %s" % err[-300:], 5)
        tip = git(root, "rev-parse", remote_ref)[1]

        # guard 1: what I read must be in the remote history
        if not is_ancestor(root, read_on, tip):
            return refuse("the commit you read on (%s) is not an ancestor of %s/%s (%s): "
                          "fetch, re-read, and redo your change" % (read_on[:12], a.remote,
                                                                   a.branch, tip[:12]))
        at_tip = entries_at(root, tip, present + removed)
        at_read = entries_at(root, read_on, present + removed)

        # guard 2: no named file changed upstream since I read it
        for p in present:
            t, r = at_tip[p], at_read[p]
            if a.new_only and t is not None:
                return refuse("--new-only: %s already exists on %s/%s" % (p, a.remote, a.branch))
            if t != r and (t is None or t[1] != mine[p]):
                return refuse("%s changed on %s/%s since %s: re-read it (git show %s:%s), "
                              "redo your change, push with --read-on %s"
                              % (p, a.remote, a.branch, read_on[:12], tip[:12], p, tip[:12]))
        for p in removed:
            t = at_tip[p]
            if t is None:
                return refuse("%s does not exist, on disk or on the remote" % p)
            if t[1] not in my_blobs:
                return refuse("%s: removal without the same content published elsewhere "
                              "is a DELETION, not a move" % p)
            if t != at_read[p]:
                return refuse("%s changed on the remote since %s" % (p, read_on[:12]))

        # temporary index: the shared index and the working tree stay untouched
        gd = git(root, "rev-parse", "--absolute-git-dir")[1]
        env = {"GIT_INDEX_FILE": os.path.join(gd, "index-push-%d" % os.getpid())}
        try:
            code, _, err = git(root, "read-tree", tip, env=env)
            if code:
                return refuse("read-tree: %s" % err, 5)
            lines = ["%s %s\t%s" % ((at_tip[p] or ("100644",))[0], mine[p], p) for p in present]
            lines += ["0 %s\t%s" % (ZERO, p) for p in removed]
            code, _, err = git(root, "update-index", "--index-info",
                               data="".join(l + "\n" for l in lines).encode("utf-8"), env=env)
            if code:
                return refuse("update-index: %s" % err, 5)
            tree = git(root, "write-tree", env=env)[1]
        finally:
            try:
                os.remove(env["GIT_INDEX_FILE"])
            except OSError:
                pass
        if tree == git(root, "rev-parse", tip + "^{tree}")[1]:
            print("nothing to push: %s/%s already has this content" % (a.remote, a.branch))
            return 0
        code, commit, err = git(root, "commit-tree", tree, "-p", tip,
                                data=message.encode("utf-8"))
        if code:
            return refuse("commit-tree: %s" % err, 5)
        refspec = "%s:refs/heads/%s" % (commit, a.branch)
        code, _, err = git(root, "push", "-q", a.remote, refspec)
        if code == 0:
            break
        print("race (attempt %d/%d): the remote moved, checking again" % (attempt, a.retries),
              file=sys.stderr)
    else:
        return refuse("%d races in a row; nothing forced" % a.retries, 7)

    # the proof: re-read the remote ref, not the push exit code
    code, out, err = git(root, "ls-remote", a.remote, "refs/heads/%s" % a.branch)
    remote_sha = out.split()[0] if out else ""
    if code or not remote_sha:
        return refuse("cannot re-read %s/%s: %s" % (a.remote, a.branch, err), 8)
    git(root, "fetch", "-q", a.remote, "+refs/heads/%s:%s" % (a.branch, remote_ref))
    if remote_sha != commit and not is_ancestor(root, commit, remote_sha):
        return refuse("commit %s is NOT on %s/%s (remote is at %s)"
                      % (commit[:12], a.remote, a.branch, remote_sha[:12]), 8)
    print("pushed and VERIFIED on %s/%s: %s" % (a.remote, a.branch, commit[:12]))
    for p in present:
        print("  + %s" % p)
    for p in removed:
        print("  - %s (moved)" % p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
