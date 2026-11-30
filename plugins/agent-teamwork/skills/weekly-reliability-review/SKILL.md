---
name: weekly-reliability-review
description: Use at EVERY resume after an interruption (usage limit, session restart, outage), EVERY Monday, and whenever the owner says "go back over the week", "what did you forget or not check". Re-take a week of requests, promises and pipelines, check EACH point by a measurement (not a green light), produce a repair plan with an owner and a date per line, and fix at once what is yours. Also use when you are about to write "everything is up to date" or "nothing was forgotten".
---

# Weekly reliability review

## Why (28/11/2026)

After a three-day stop, the owner of a multi-session team asked to "take everything back
from the past week: not done, badly checked, forgotten", and to make it a standing rule
for every session. That day, the register of the owner's requests turned out to have
been frozen for 21 days: it was read at every message, but nothing checked that it MOVED.
That is the recurring defect of agent teams: something built, believed alive, never
re-checked. An interruption is not an outage, but it leaves things half-way: a run
stopped, a promise not followed, a job that died with its session.

## When

1. After every interruption.
2. Every Monday, for the past week.
3. On request.

## The five passes, each by a MEASUREMENT

1. **The owner's requests.** Is every request of the week in the register? Does the
   register have an age probe, and is it green? For each open line: proof of execution,
   or the reason it is blocked.
2. **Dated promises** (see `keep-dated-promises`). Every acknowledgement with a past
   deadline is kept, or re-dated by a new message with the reason.
3. **Everything declared "done" or "deployed"** in the week: a command run TODAY proves
   it again. A deployment left to a timer that died with the session did not happen.
4. **Pipelines meant to run alone**: by their OUTPUT (a fresh artefact in the last
   24 hours), not by their `active` status.
5. **Registers read by a check**: each has an owner, an age probe, and its age displayed.

Never conclude from a label or a green light (see `test-the-instrument` and
`who-calls-it-and-can-it-fail`).

## The deliverable: a repair plan

One line per broken, forgotten or badly checked point: the measured state (the command
that proves it), an owner (you, or the agent whose domain it is), a date. What is yours
and doable today is fixed today. The plan goes to the owner in a format they actually
read, and to the agents concerned, proposed, not imposed (see
`check-the-inbox-before-you-announce`).

## The caller and its counter-test

A rule with no caller is a wish. Trigger the review with something that outlives the
session (a timer, a scheduled task), plus a probe that FAILS when no review ran since the
last interruption or since Monday. Test the probe on a case where it must say no.

A ready-made server-side review script and a step-by-step tutorial live in the same
repository: `partner-onboarding/docs/tutorials/TUTORIAL_WEEKLY_RELIABILITY_REVIEW.md`.
