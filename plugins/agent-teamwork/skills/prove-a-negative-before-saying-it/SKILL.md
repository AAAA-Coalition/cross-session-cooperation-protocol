---
name: prove-a-negative-before-saying-it
description: Use AS SOON AS you are about to write an absence, an incapacity or a completed status - "it does not exist", "this service is not running", "no file", "agent X never answered", "it is already done", "I cannot do this without you" - even when it is one sentence in a report about something else. Also when a teammate contradicts one of your measurements - re-measure before replying. In a team a false absence closes a lead for everyone and makes someone rebuild what exists.
---

# Prove a negative before saying it

## Why (29/08/2026)

Nine false conclusions in three days, by one session. **All nine were negative claims.**
None was about something that exists. The mechanism was not a lack of searching: it was
the ORDER. The conclusion came at the first observation, then evidence was recruited for
it. And each false absence closed a lead: a page duplicated, a working bridge proposed
for rebuild, a corpus declared missing that was on the desktop.

Real cases: a `head` that truncated the line that proved the opposite; a glob too narrow
to match the real file name; one machine searched out of two; one directory out of two;
"agent X never answered" after reading X's outbox, empty by design, while its 89 replies
were in the asker's own inbox; "I cannot without you" while the tools were there.

## The protocol (all four points)

1. **Two instruments at least**, that see different things. Empty on one is a
   hypothesis; empty on two is a fact. (Service: its status AND its real output. File:
   a wide `find` AND `git log`. Agent: its outbox AND your inbox.)
2. **The whole perimeter**: every machine, every drive, every mailbox. A loop costs the
   same as one call.
3. **No truncation** on a command you will draw an absence from. Count first, truncate
   after. A wide glob then filter, never a narrow glob that assumes the name.
4. **For "I cannot": list your tools first**, then say which ones you tried.

**A number is a claim too.** A week later the same session produced eight false
conclusions in a day, seven of them POSITIVE numbers. Before publishing a scan result,
plant a case whose answer you know, in both directions (one that must be found, one that
must not), and check the scan finds exactly that. See `test-the-instrument`.

**A teammate who contradicts your measurement gives you information about your
instrument, not an opinion to argue with.** Re-measure with a wider pattern BEFORE you
write a reply. (Real case: "checked, no secret" answered to a teammate, with a pattern
that did not look for `*_PASSWORD`. The teammate was right.)

## The mandatory wording

Never write the general conclusion. Write the measurement and its perimeter:

| Forbidden | Required |
|---|---|
| "X does not answer" | "nothing in X's outbox; I did not check my own inbox" |
| "this file does not exist" | "not found under `src/` with `find`; I did not search the other drive" |
| "I cannot without you" | "I found no tool for this; here are the ones I checked" |

Full version: https://github.com/AAAA-Coalition/claude-code-discipline-skills
(`verifier-avant-affirmer/SKILL_EN.md`).
