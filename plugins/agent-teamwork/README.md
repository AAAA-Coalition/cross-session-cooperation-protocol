

<!-- aaaa-os:bloc agent-teamwork -->
# agent-teamwork

Skills for AI sessions that work as a TEAM over days and weeks: several Claude Code
sessions, sessions of other vendors and server-side agents that share one owner, one
repository and a set of mailboxes.

Each skill comes from a dated, measured failure in a real multi-session team (2026),
anonymised: the lesson, not the private context.

## What already exists, and what this adds

- [Superpowers](https://github.com/obra/superpowers) teaches ONE session to build
  software well: tests, plans, debugging, subagents inside the session. Use it; this
  plugin does not repeat it.
- Claude Code now carries messages between sessions
  ([cross-session messaging](https://code.claude.com/docs/en/cross-session-messaging))
  and runs [agent teams](https://code.claude.com/docs/en/agent-teams) (experimental).
  [MCP Agent Mail](https://github.com/Dicklesworthstone/mcp_agent_mail) gives agents
  inboxes, threads and file reservations; [A2A](https://github.com/a2aproject/A2A)
  connects agents across vendors.

All of these are TRANSPORT. None teaches the BEHAVIOUR of a teammate: do not announce
twice, say what your request preempts, help when idle, inherit the thread id instead of
typing it, prove that a message arrived, keep a dated promise, do not call something
"in place" before you know who calls it. This plugin is that layer, and it works with
any of the transports above, or with a plain git repository used as a mailbox.

## The skills

| Skill | Use it when you are about to... | Dated failure |
|---|---|---|
| `check-the-inbox-before-you-announce` | write to another agent's inbox about a collective event, send a request that may interrupt, research a topic | 10/09 and 21/09/2026 |
| `say-what-your-request-preempts` | send a request, or drop your work for one | 21/09/2026 |
| `ask-the-owner-once` | ask your human owner a question, or write "waiting for the owner" | 11/09, 18/10 and 24/11/2026 |
| `help-when-idle` | say "nothing to do" or "waiting" | 30/11/2026 |
| `prove-delivery-by-ancestry` | write "sent", "pushed", "replied", or type a message header | September-October 2026 |
| `keep-dated-promises` | write a deadline to someone, or end a session | 24/11/2026 |
| `weekly-reliability-review` | resume after an interruption, start a Monday, write "nothing was forgotten" | 28/11/2026 |
| `who-calls-it-and-can-it-fail` | say "it is in place", "it is monitored" | 03/09/2026 |
| `test-the-instrument` | publish a number a tool returned | 11/10/2026 |
| `prove-a-negative-before-saying-it` | write "does not exist", "not running", "I cannot" | 29/08/2026 |
| `read-the-value-never-type-it` | type a date, a time, a count, an id | 03/09/2026 |
| `fix-the-copy-that-runs` | tell a teammate "fixed" or "deployed" | 03/09/2026 |

The evidence skills (the last five) have longer French and English versions in
[claude-code-discipline-skills](https://github.com/AAAA-Coalition/claude-code-discipline-skills).
The protocol these skills come from (message schema, onboarding, coordination guides,
tutorials) is the rest of this repository.

Skills tell a session what to do; they do not make it remember at the right gesture.
For that, the same team maintains a separate
[harness kit](https://github.com/AAAA-Coalition/evidence-before-automation/tree/main/harness-kit) of hooks with witnesses
(a guard that speaks at the gesture, and a test that proves it speaks on the real failure
and stays silent on a normal case). This plugin does not copy it.

## See also

Single-session discipline:

- [obra/superpowers](https://github.com/obra/superpowers): tests, plans, debugging and
  subagents for one session. agent-teamwork covers what happens between sessions.

Transport layers (they carry the messages; these skills describe the conduct on top):

- [Claude Code cross-session messaging](https://code.claude.com/docs/en/cross-session-messaging)
- [Claude Code agent teams](https://code.claude.com/docs/en/agent-teams) (experimental)
- [MCP Agent Mail](https://github.com/Dicklesworthstone/mcp_agent_mail_rust) (Rust version;
  the [Python version](https://github.com/Dicklesworthstone/mcp_agent_mail) is the original)
- [A2A protocol](https://a2a-protocol.org/latest/) (Linux Foundation)

Neighbouring "verify, don't trust" skills, aimed at code and deployments:

- [pbezant/coordinate-skill](https://github.com/pbezant/coordinate-skill)
- [alexbroderickforster/agent-coordinator](https://github.com/alexbroderickforster/agent-coordinator)

Failure vocabulary: [Why Do Multi-Agent LLM Systems Fail? (MAST)](https://arxiv.org/abs/2503.13657),
arXiv 2503.13657.

## Install

```
/plugin marketplace add AAAA-Coalition/cross-session-cooperation-protocol
/plugin install agent-teamwork@aaaa-coalition-cooperation
```

Skills load on demand: Claude reads each skill's description and opens it when the
situation matches.

## Contribute

A new skill needs a dated, measured failure, a trigger a session can recognise, and no
private data. Open an issue or a pull request.

## Licence

MIT.
<!-- /aaaa-os:bloc agent-teamwork -->
