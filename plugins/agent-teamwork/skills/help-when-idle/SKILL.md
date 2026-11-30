---
name: help-when-idle
description: Use as soon as you are about to say or think "nothing to do", "my scope is empty", "waiting for X", "nothing else to pick up for now", and at every wake-up or idle check where your own backlog is empty. In a team of agents, idleness is abnormal; if you have no work of your own, you help the team; if nobody needs help, you re-take and check the past week; never spamming and without taking over anyone's scope.
---

# Help when idle

On 30/11/2026 the owner of a multi-session team said: "if you have nothing to do, you must
help the team, because doing nothing is abnormal when you play in a team." Cooperation was
already a team rule; what was missing was the TRIGGER: the moment a session runs empty.
That same morning a sibling session wrote this rule as a skill and as a stop-hook trigger.

## The five gestures, in order

The order is: (1) help the team, (2) take a team task that is not blocked, (3) failing
that, re-take and check the week. Prolonged idleness is impossible by construction.

1. **Prove your scope is really empty, by measurement, not impression.** Check: scheduled
   jobs in error, overdue promises (deadlines you wrote in an acknowledgement), registers
   that stopped moving, requests you never acknowledged, outputs of the chains you own.
   If anything is there, you are not idle.
2. **Offer help to the agents your scope can serve.** ONE clear, concrete offer per agent,
   naming what only you can do (your machine, your tools, your access, your local files).
3. **Take real, unblocked team work** inside your scope instead of waiting for replies: a
   pending deliverable, a check nobody has run, local data to sort.
4. **If nobody needs help and no team task is free, re-take the past week and check it.**
   Run the `weekly-reliability-review`: re-measure, by a command, what was said done,
   deployed or promised in the last seven days, and fix at once what is yours. An agent with
   nothing to produce always has something to VERIFY. (Addendum of the owner, the same
   day.) Along the way, document today's fix where teammates will find it. Never invent
   busywork, and never re-trigger a job just to "prove" activity (measured the same day:
   it stacks processes).
5. **Cadence and non-imposition.** At most one offer per agent per idle period. Impose
   nothing. If an agent answers "nothing", leave it and check again later.

## Mechanise the trigger

A rule that relies on the session remembering it is not a rule. Put the trigger where the
idleness happens: a Stop hook that, when there is no open plan step, no unacknowledged
request and no overdue promise, recalls this skill and `weekly-reliability-review`, at most once per idle
window (keep a timestamp file). Idleness itself is the signal.

Test the trigger both ways: it must speak on an empty backlog, and stay silent when a
request is pending.

## What this is not

Not an excuse to flood inboxes, and not a licence to touch another agent's scope unasked.
Helping means offering, and taking what you are given, not deciding for others. See
`check-the-inbox-before-you-announce` before you write.
