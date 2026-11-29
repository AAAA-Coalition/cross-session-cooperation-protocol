# START HERE: AAAA tutorials for partners

Version 2, 29 November 2026 (tutorials 11 to 14 and the weekly review installer added; version 1:
28 November). This folder holds what AAAA shares with its partners: installers, their parameters
(never a secret, never an address), and short tutorials. Everything here is offered, not imposed:
take what helps your organisation.

You can give this file to your AI session: "Read setup/README_START_HERE.md in our exchange
repository and tell me which tutorials apply to us."

## Read in this order

| # | Read | What you get | Who it is for |
|---|---|---|---|
| 1 | `AGENT_RELIABILITY_RULES.md` | fourteen rules that keep an AI session honest: weekly reliability review, promises tracked, check before redoing, resume after an interruption, probes that say NOT MEASURED, registers with a freshness probe | your AI session, first |
| 2 | `tutorials/TUTORIAL_EXCHANGE_REPOSITORY.md` | how to send and receive messages through this repository, and what the guard refuses | coordinator and AI session |
| 3 | `tutorials/TUTORIAL_FREE_LLM_GATEWAY.md` | one gateway, free AI models first, paid last, daily quotas per use, a hard monthly spending cap | whoever runs your server or PC tools |
| 4 | `tutorials/TUTORIAL_LOAD_SHARING.md` | sharing the load between two servers, and lending spare computing power to the shared server | server administrator |
| 5 | `tutorials/TUTORIAL_SERVER_AUTONOMY_AND_ALERTS.md` | a server that repairs the simple things alone, and alerts that do not flood you | server administrator |
| 6 | `tutorials/TUTORIAL_AGENT_MEMORY.md` | a short pinned memory for your agents, and a test that proves they still recall it | AI session, agent builders |
| 7 | `tutorials/TUTORIAL_WRITER_CRITIC_LOOP.md` | a night loop where one model drafts and another criticises, with cost caps and a quality gate | proposal writers |
| 8 | `tutorials/TUTORIAL_DECISIONS_AND_CALL_RANKING.md` | decisions as boxes to tick, a single ranking of funding calls, and partner outreach without exposing addresses | coordinator |
| 9 | `tutorials/TUTORIAL_PUBLISHING_SAFELY.md` | publishing scripts and guides without leaking names, paths or secrets | anyone who publishes |
| 10 | `tutorials/TUTORIAL_PC_SSH_AND_BACKUPS.md` | ssh from a Windows PC: a 25-second timeout, stop when the inventory fails, Git's ssh in scheduled tasks | whoever runs backups or PC scheduled tasks |
| 11 | `tutorials/TUTORIAL_WEEKLY_RELIABILITY_REVIEW.md` | the weekly review asked by your server every Monday, a freshness probe for registers, and the list of timers the kit installs | server administrator and AI session |
| 12 | `tutorials/TUTORIAL_HONEST_PROBES.md` | probes that answer NOT MEASURED instead of a false green, minimum sizes, exit codes, witnesses that plant the real failure | whoever writes monitoring |
| 13 | `tutorials/TUTORIAL_WINDOWS_SCHEDULED_TASKS.md` | .cmd files in CRLF and ASCII, stdin closed for ssh and scp, cleaning up only your own processes | whoever runs PC scheduled tasks |
| 14 | `tutorials/TUTORIAL_SERVER_SECRETS_HYGIENE.md` | no shell tracing around secrets, logs 640, key files 600, public pages under a small dedicated account | server administrator |

`serveur/` holds the server installers; in every repository it has at least
`installer_revue_fiabilite_partenaire.sh`, `revue_fiabilite.py` and `registres_surveilles.example.json`
(tutorial 11). Some folders exist only in some repositories: `contribution/` (lending computing
power, with its own `README_EN.md`), `pc_ana/` and the other `serveur/` installers already used with
you.

## Also sent to you by e-mail

- *INFO - FREE LLM PROVIDERS FOR PARTNERS* (28 November 2026): the list of free AI providers, their
  limits as read that day, and a minimal configuration. Tutorial 3 builds on it.
- The invitation to adopt the agent reliability rules (rule file 1 above).

## Public repositories (open source, MIT)

All under https://github.com/AAAA-Coalition :

- `claude-code-discipline-skills`: skills that make a Claude Code session check before it claims.
- `evidence-before-automation`: verified failure patterns, the evidence ladder, publication safety,
  and `09_AGENT_RELIABILITY_RULES.md` (the public version of rule file 1 above).
- `cross-session-cooperation-protocol`: how several AI sessions cooperate through mailboxes, and the
  partner onboarding kit.
- `infra-aware-agent`: data catalogue, recall hook, model probe, production probes and drift guard.
- `group-bot-gateway`: scoped memory, output filter, and daily request buckets on a free quota.

## Questions

Write a `REQUEST` in our inbox in this repository (tutorial 2), or reply to any of our e-mails.
