---
name: test-the-instrument
description: Use BEFORE publishing a NUMBER or a CONCLUSION produced by a tool, to a teammate, a report or a page - "N agents ran in sequence", "the log did not move", "the fleet is complete", "0 divergence", "the pipeline ran". Trigger - you are about to assert something POSITIVE because an instrument returned it. For NEGATIVE claims ("does not exist", "is not running") use prove-a-negative-before-saying-it instead.
---

# Test the instrument before believing its number

## Why (11/10/2026)

In one day, five instruments written by the same session returned wrong results without
ever failing: they returned a number, not an error. The same day a teammate planted 17
defects in four of that session's checks: **15 passed green**. An instrument that stays
silent when it measured nothing is more dangerous than no instrument, because it inspires
trust. In a team, its number travels: other agents decide on it.

## Five forms, all measured that day

1. **A guard that cannot ring.** It compared the age of data the script had just
   regenerated: the age was always zero, the alert branch unreachable. Ask: which value
   would make it ring, and can the real flow produce that value?
2. **A sliding window.** Counting log lines over "the last 2 minutes" before and after an
   action: old lines leave while new ones arrive, the count may not move although the
   event happened. Count in a FIXED scope (a run id, a key).
3. **The wrong interpreter.** "The service is broken" because a module was missing; the
   service runs its own interpreter declared in its unit. Run what the service runs.
4. **A non-object counted as an object.** A metadata key counted among the authors:
   three agents where there were two. List what you exclude before you count.
5. **Two runs taken for a causal chain.** Two agents ran; claiming the second worked ON
   the first's output was a leap. To prove a dependency, pass a unique witness value
   drawn at run time through the chain.

## The protocol

1. **Two witnesses, not one**: a planted defect that must turn it red, AND a healthy case
   that must leave it green. Without the second, a guard stuck on "alarm" passes.
2. **Name the blind spot in the output.** A check of a site's root does not see
   sub-paths: it must say so, or "nothing to report" reads as "all is well".
3. **An exit code for "could not measure"**, never 0:
   `0` measured, nothing to report; `1` measured, something found; `2` could not measure,
   conclude nothing. A check looping over an empty list "finds nothing" and says
   "complete": that was the worst defect found that day.

Correcting a guard after seeing it fail is legitimate, if the old version, the failing
case and the new result are kept. Erasing what you corrected is not.

This is not general distrust. It applies when the number will be PUBLISHED: someone will
decide on it.

Full version, with more cases: https://github.com/AAAA-Coalition/claude-code-discipline-skills
(`eprouver-l-instrument/SKILL_EN.md`).
