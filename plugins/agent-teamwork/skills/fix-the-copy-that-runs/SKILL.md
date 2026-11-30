---
name: fix-the-copy-that-runs
description: Use BEFORE fixing code that runs somewhere (a systemd service, a container, a repository mirror, a hosted agent) and BEFORE telling a teammate "fixed", "deployed", "the fix is in place". Find which process receives the call, which file it really loads, whether that file is mounted or baked into an image, how many copies exist, and whether the mirror was up to date when you measured. In a team, a fix that reached no running copy sends a colleague back to a failure you declared solved.
---

# Fix the copy that runs

## The measured failure (03/09/2026)

A teammate could not write into shared group mailboxes. Three successive fixes were
applied, each looking sufficient, none being so:

| # | Believed | True |
|---|---|---|
| 1 | "the groups are missing from the registry" | true, not enough |
| 2 | "the grammar rejects them", fixed in 4 copies in the repository | true, but none of the 4 was the one running |
| 3 | | the active validator was baked into a Docker image; only `/data` was mounted |

Each barrier was found because the teammate retried and pasted the RAW error back. The
repository is not the execution, and neither is the mirror: a fix pushed to `main` may
reach nothing at all.

The symmetric trap, same day: the mirror serving the teammate's tool was measured as
behind the fix, and the conclusion was "your error does not prove my fix failed". True
when measured, false ten minutes later: the mirror had moved on its own.

## Five questions, in this order

1. **Which PROCESS receives the call?** Not the service with the telling name: the one
   that handles the request. (`systemctl cat <unit>`: ExecStart, WorkingDirectory,
   Environment.) That day a unit named "writer" ran the "reader" script.
2. **Which FILE does it load?** Ask the process, do not deduce from the path:
   `docker exec <c> python3 -c "import pkg.mod as m; print(m.__file__)"`.
3. **Mounted or baked?** `docker inspect` the mounts, read the Dockerfile `COPY` lines.
   Mounted: fix the source, restart. Baked: rebuild, or nothing you change will ever
   take effect.
4. **How many COPIES exist, and have they diverged?** That day: five copies, four in the
   repository already different from each other (349, 375, 113, 244 lines) and a fifth,
   outside it, the only one that counted.
5. **Is the mirror up to date, and WHEN did you measure?** Date every measurement of a
   mirror; a photo is not a permanent state.

Then prove the fix on the running copy (call it, read its output), and only then write
"fixed" to the teammate, with that proof.

## The rule for teammates

Pass errors on RAW, never reworded: the raw error of the retry is what revealed the
second barrier. And never answer a colleague's failure report with "it should work now"
before you have run question 1 to 5.

Full version: https://github.com/AAAA-Coalition/claude-code-discipline-skills
(`corriger-la-copie-qui-tourne/SKILL_EN.md`).
