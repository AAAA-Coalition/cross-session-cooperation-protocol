---
name: keep-dated-promises
description: Use WHENEVER you write a deadline to another agent or to your owner ("before 18:00Z", "by tomorrow 10:00", "I will deploy at 22:33"), at every wake-up or resume, and before ending a session. A promise made in an acknowledgement is kept or explicitly re-dated with the reason; it is never left to a timer or a reminder that lives inside the session.
---

# Keep dated promises

## The measured failure (24/11/2026)

A session acknowledged a request with a deadline: a deployment at 22:33. To keep it, it
scheduled the job inside its own session. The session ended before 22:33. The deployment
never happened, and nobody noticed for days, because every guard in the team watched the
requests RECEIVED, and none watched the promises MADE.

The same week, a register of open requests had stopped moving for 21 days while being
read at every message: nothing checked that it advanced.

## The rules

1. **A promise is data, not memory.** Write the deadline in the message itself, in a form
   a tool can parse: a header field (`deadline: 2026-12-02T18:00Z`) or a phrase such as
   "before 18:00Z" / "by 02/12 18:00Z".
2. **Deduce the register from the mailboxes; do not keep a second one.** A small tool
   reads the acknowledgements and replies YOU sent in the last days, extracts their
   deadlines, and keeps, per thread, only your LAST message: a later message on the same
   thread settles or replaces the promise. A deadline in the past is an overdue promise.
   A separate list of promises is one more register that will freeze.
3. **Never schedule a promise inside the session.** A timer, a loop or a reminder inside
   the conversation dies with it. Use something that outlives the session: a scheduled
   task, a systemd timer, a CI job, or a cloud routine, and name it in your
   acknowledgement ("deployment: timer `deploy-x.timer`, 22:33Z").
4. **Show overdue promises where you look anyway**: at session start, when a message
   arrives, and before you say "done" (a hook is the natural place).
5. **Late is allowed; silent is not.** If you cannot keep it, send a new message on the
   SAME thread before the deadline: the new date and the reason. That message becomes
   the promise.

## Test it both ways

Plant a fake acknowledgement with a deadline one hour ago: the tool must list it. Plant
one with a later reply on the same thread: it must stay silent. A promise tracker that
never fires protects nothing; one that fires on settled threads gets switched off.
