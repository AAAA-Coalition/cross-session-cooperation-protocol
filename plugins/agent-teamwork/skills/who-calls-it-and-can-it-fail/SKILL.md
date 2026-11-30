---
name: who-calls-it-and-can-it-fail
description: Use BEFORE saying "it is in place", "it is monitored", "the check exists", "the dashboard is up to date", "the tool is deployed", and right after writing a script, self-test, canary, widget or page when you are about to move on. Two questions, in this order - WHO CALLS IT, and CAN IT FAIL? Then replant the real defect and watch the check fall.
---

# A check with no trigger runs zero times

On 03/09/2026 the owner of a multi-agent setup asked why decisions were missing from a
generated status page. Two bugs lived in the generator (a key read under the wrong name,
a date frozen for 10 days). The root cause was elsewhere. Measured before answering:

| Where a caller of the generator was searched | Found |
|---|---|
| repository (`*.sh *.py *.md *.service *.timer *.yml *.ps1`) | 0 |
| server: systemd timers, units, root crontab | 0 |
| workstation: 22 scheduled tasks | 0 |

The generator had no trigger. It ran when someone remembered, which is why it was wrong
for ten days and nothing said so. The same week: eight tools built and never wired.

## The order matters

A teammate proposed the right tool: a self-checking canary "triggered on every write".
The mechanism was right, the order wrong: there was no automatic write to hook it to.
A self-test inside a script nobody calls runs zero times and catches nothing.

Always: **1) the trigger, 2) the witness.**

## The two questions, out loud

1. **Who calls it?** Acceptable answer: a systemd unit, a scheduled task, a cron line, a
   hook, a CI job, by name. Unacceptable: "I run it."
2. **Can it fail?** A check that cannot return a negative verdict is decoration.

## The counter-test: replant the bug

Do not just watch the witness pass. Replant the real defect and check it falls:

```
date frozen at an old value   -> T1 + T2 fall, exit code 2
one card removed              -> T3 falls
store 10 days old             -> T4 falls
nominal state                 -> 4/4 pass, exit code 0
```

Test the PRODUCT, not the script's own functions: a test that walks the same code path as
the bug inherits the bug. The page self-test reads the generated HTML; it does not reuse
the date function that was wrong.

## "Ready" is not proof

A scheduled task shows `Ready` before it has ever run; a service shows `active` while
producing nothing. Fire it for real and read three things: it ran (last run time), it
succeeded (exit code), it PRODUCED (the output or log moved). On Windows,
`LastTaskResult = 267009` (0x41301) means still running, not failed.

## What the trigger may do

Regenerate, check, and when a witness falls, raise a signal where a human or a team inbox
will see it. It does not fix, coordinate or decide. Asked "do we need an agent to manage
the dashboards?", the answer was no: a clock was missing, not intelligence.
