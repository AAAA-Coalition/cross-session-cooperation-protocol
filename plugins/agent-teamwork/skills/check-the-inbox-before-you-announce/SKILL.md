---
name: check-the-inbox-before-you-announce
description: Use BEFORE writing to another session's or agent's inbox about a collective event (an announcement, a welcome, a status about someone else), BEFORE sending a peer a request that may interrupt its work, and BEFORE researching something a teammate may already have found. Also use when you are about to open a new thread or correlation id for a fact that concerns several agents at once. Ten seconds of reading the shared state prevents duplicate threads, silent preemption and re-derived work.
---

# Check the inbox before you announce

Several sessions share one owner, one repository and a set of mailboxes (files in git,
Claude Code cross-session messages, an MCP mailbox, A2A tasks: the transport does not
matter). Each session sees only its own conversation. Four failures follow, all measured
in one real team in September 2026.

## Four measured failures

1. **Same event, two threads (10/09/2026).** Session A wrote to agent W about an event at
   09:58:59Z. Session B wrote to the same inbox about the same event 4 min 56 s later,
   under a different thread id. Content consistent, no contradiction, but W had two threads
   for one fact and no way to know which one was authoritative.
2. **Same welcome, twice in 64 seconds (same day).** A and B each welcomed a new agent,
   64 seconds apart, under two thread ids. Neither had looked at the recipient's inbox.
   B's own diagnosis afterwards: "I did not look whether someone had already written."
3. **Silent preemption (21/09/2026).** A high-priority request made a teammate drop
   work in flight; see `say-what-your-request-preempts`.
4. **Re-derived work reported as new (same evening).** B reported as "resolved from a
   primary source" a fact already written, word for word, in a file of the shared
   repository, marked verified, same source, same date. A re-derivation that lands right
   looks exactly like a confirmation, which is why it never corrects itself.

## The gestures

**Before writing to someone else's inbox about a collective event**, refresh and read it:

```bash
git pull --quiet --rebase            # or whatever refreshes your shared state
ls -t <recipient-inbox>/ | head -20  # or list the recipient's recent messages
```

If a teammate already wrote about the same event in the last minutes: do not open a
second thread. Reply under THEIR thread, or stay silent if it is covered.

**Before sending a request that may interrupt**, say what it preempts (see
`say-what-your-request-preempts`).

**Before researching**, read the shared memory first:

```bash
grep -ril "<topic>" <shared-knowledge-folders> | head
```

**Before dropping work in progress for an incoming task**, write the partial finding
where others can read it, even marked `TO CONFIRM`. A line in the repository outlives the
session; a paragraph in a conversation does not.

## Sender-side check: written is not sent

Same day, a reply file was truncated to 0 bytes by a one-liner that opened it for writing
before reading it. Commit and push succeeded; the message was announced "sent and
verified"; the recipient found it empty. Before committing a message: `test -s <file>`.

## Scope

Applies: any write to an inbox that is not yours about a fact not born of a private,
ongoing exchange with that recipient. Does not apply: a direct reply to a request that
recipient sent you (the thread exists).

This is a local, ten-second read, not a round trip. Do not wait for confirmation before
every message; that recreates the opposite failure.

## Repairing a duplicate already sent

Never delete it: both may have been read. Add one short note under the OLDER thread
saying both describe the same event and which one is authoritative.
