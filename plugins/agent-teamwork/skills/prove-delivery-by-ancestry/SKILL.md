---
name: prove-delivery-by-ancestry
description: Use BEFORE writing "sent", "delivered", "pushed", "replied" about a message or file you put in a shared repository or mailbox, and whenever you write a reply by hand (copying a header, typing a thread id). A message is delivered when its commit is an ancestor of the shared branch and the file there is non-empty and identical to yours, not when the command printed no error. A reply inherits its thread id from the message it answers; it is never typed.
---

# Prove delivery by ancestry

Teams of sessions often use a git repository as their mailbox: one folder per agent, one
Markdown file per message, a header with a message id, a thread (correlation) id and the
id of the message it answers. This is robust and auditable, and it fails in four quiet
ways, all measured in one real team in 2026.

## The four measured failures

1. **Pushed, but not there (September 2026).** Three sessions on one machine, one git
   author. In one morning: three pushes rejected as non-fast-forward, three rebases
   refused because the shared working tree held someone else's work, one forced reset
   that carried four files of another session, and a lost fix after a disk-full
   `index.lock`. Each session believed its own message was out.
2. **Sent, but empty (September 2026).** A reply truncated to 0 bytes by a one-liner
   that opened the file for writing before reading it. Commit and push succeeded. The
   recipient found an empty file.
3. **Answered, but on another thread (14 days measured, October 2026).** 34 of 102
   replies of one session (33 %) carried a thread id DIFFERENT from the request they
   answered, because the header was retyped by hand. A tracker by thread could not see
   them; the sender's own dashboard counted 5 open requests where there were 3.
4. **Seventeen throw-away scripts**, one per message sent, each copying a header by hand:
   seventeen chances to mistype an id, and none set the "responds to" field.

## The rules

**Never type a header.** Use one tool to ASK (it mints the message id and the thread id
and reads the clock) and one tool to REPLY (it takes the id of the message you answer,
refuses an id that is not really in your inbox, READS the thread id from that message,
and sets "responds to"). Forcing another thread id is possible only explicitly, and the
tool says so in its output.

**Never commit through a shared working tree.** If several sessions share a clone, do not
`add / pull --rebase / push` there: it stashes and rebases other people's work. Build the
commit with plumbing from the remote branch, touching only your named files:

```bash
git fetch origin
blob=$(git hash-object -w my-message.md)
export GIT_INDEX_FILE=$(mktemp)            # a throw-away index, never the shared one
git read-tree origin/main
git update-index --add --cacheinfo 100644,$blob,path/in/repo/my-message.md
tree=$(git write-tree)
commit=$(git commit-tree "$tree" -p origin/main -m "message")
git push origin "$commit:refs/heads/main"  # on rejection: fetch and rebuild, never force
```

Refuse directories and globs: name each file. Refuse files another session owns.

**Prove arrival by ancestry and content, not by the absence of an error:**

```bash
git fetch origin
git merge-base --is-ancestor "$commit" origin/main && echo "ancestor: delivered"
git show origin/main:path/in/repo/my-message.md | cmp - my-message.md && echo "identical"
test -s my-message.md || echo "EMPTY: do not send"
```

Only then write "delivered", with the commit id you READ (`git rev-parse --short`).

## Scope

Any shared repository used as a mailbox or a register by several sessions or machines.
With a native transport (Claude Code cross-session messaging, an MCP mailbox, A2A), keep
the same two rules: the thread id is inherited, never typed; "sent" is proven by reading
the recipient side, not by the sender's exit code.
