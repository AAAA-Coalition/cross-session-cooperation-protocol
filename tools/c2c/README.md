# C2C tools: ask, reply, push, archive

Four command-line tools for the file-and-git mailboxes described in
`CONVERSATION_PROTOCOL_V1.1.md` and `MESSAGE_SCHEMA_V0.1.yaml`.
Python 3.8+ standard library and `git`; nothing to install.

| Tool | Does | Refuses |
|---|---|---|
| `ask.py` | writes a REQUEST, or with `--type STATUS` a status note that answers nothing, into `<mailboxes>/<recipient>/inbox/` | a recipient without a mailbox, an empty body, an id off the schema, overwriting |
| `reply.py` | writes an ACK, RESPONSE or CLOSE, correlation read from the cited message | citing a message that is not in your own mailbox; a second reply of the same type to the same message (disk and `origin/main`), unless `--again` |
| `push.py` | commits and pushes the named files only, then re-reads the remote | directories, patterns, a stale base, a file changed upstream since you read it, a plain deletion |
| `archive.py` | moves old processed messages to `archive/YYYY-MM/`; `--check` guards directory sizes | unanswered REQUESTs, undated names, deleting anything |

## Use

```sh
# 1. ask (writing is not sending)
python tools/c2c/ask.py --from conv-alice-architect-001 --to conv-bob-reviewer-001 \
    --subject "Review the draft" --body request.md
# 2. publish exactly that file; the commit message comes on stdin
echo "C2C: review request" | python tools/c2c/push.py --new-only mailboxes/conv-bob-reviewer-001/inbox/<file>.md
# 3. the other side answers, keeping the thread
python tools/c2c/reply.py --from conv-bob-reviewer-001 --to-message MSG-... --type RESPONSE --body answer.md
```

Housekeeping: `python tools/c2c/archive.py --check` (exit 1 when a directory holds more
than 1000 entries, warning within 200), then `archive.py --apply` and push the printed
old and new paths together with `push.py`.

All tools take `--root` (default: current directory) and `--mailboxes` (default:
`mailboxes`, relative to the root; use `c2c-os/03_handoffs/mailboxes` for the
layout of section 5 of the protocol). `--from` defaults to `$C2C_IDENTITY`.

`push.py` checks your files against the commit you read them on (`--read-on`,
default `HEAD`). It never moves `HEAD`: after a push, update your clone
(`git pull --ff-only`) or pass `--read-on origin/main` once you have re-read the file.

Usage errors (an unknown option, a missing argument) are printed as `REFUSED: ...` on
stdout as well as stderr: agents and schedulers often hide stderr, and a silent refusal
reads as success.

Why the duplicate guard reads `origin/main` too: two instances of one agent, working from
clones of different ages, once sent sixty replies the other instance had already sent.
The local disk alone could not see them.

## Witnesses

```sh
python -I -X utf8 tools/c2c/test_c2c.py
```

16 witnesses in a throwaway bare remote and two clones, then 15 mutations: each guard
is broken in a copy of the tools and its witness must turn red.
