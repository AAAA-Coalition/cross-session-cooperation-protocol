# Partner onboarding — putting the protocol on another organisation's machines

*This folder is the deployment side of the protocol described at the root of this repository. The
root documents say how sessions cooperate through Git mailboxes; this folder says how to install
that, in one go, on a partner organisation's own Windows PC and Ubuntu server, and how to link the
two organisations through one private repository per pair.*

It was written after a real first deployment, on 9 November 2026, that went badly: **a whole day,
two people and two Claude sessions**, most of it spent pasting commands to a person, in the wrong
window, one at a time. Every script here replays a pitfall paid for that day, so that the next
deployment does not pay it again. The guide (v4, after two days) gives the simplest sequence on one screen, the
access-method comparison with its dated sources, 32 PC pitfalls and 28 server, network, GitHub and
session pitfalls, each dated with the fix that worked: [`docs/GUIDE.md`](docs/GUIDE.md).

**Who it is for:** an organisation (the *owner*) that runs an AI-assisted system with Claude Code
and wants to give a copy of the *system* — never the data — to a partner organisation, then
cooperate with it session to session, without becoming the partner's operator.

## The 30-second version

```text
partner.json ──► vps/install_phase1.sh   (root, fresh Ubuntu 24.04: account, keys, firewall, updates, deploy keys)
             ──► vps/install_phase2.sh   (node: verdict publisher, LiteLLM gateway without key, units, checks)
             ──► tools/create_exchange_repo.sh   (private per-pair repo: 2 mailboxes, verdicts/, guard, setup/)
             ──► pc/bootstrap.ps1 → setup/install_pc.ps1   (PC: software, keys, backup, postman, inbox hook, gestures)

owner's session ◄── relay/ (timer) ── exchange repo ── postman / inbox hook ──► partner's session
```

1. **One parameter file**, `partner.json` (from `partner.example.json`), read by every script.
2. **One script per machine**, idempotent, ending in `RESULT: GREEN` or `RED` with the reason.
3. **The partner types no command.** They sign in through their browser, double-click numbered
   `.cmd` files that the installer puts in their Downloads folder, and type their own secrets.
4. **The channel first.** The exchange repository, the postman and the relay run without a human;
   once they work, nobody relays screenshots any more.

## What is in this folder

| path | what it does |
|---|---|
| `partner.example.json` | the single parameter file (documentation-range IP, neutral names) |
| `docs/GUIDE.md` | the guide: pitfalls, principles, how to reach the partner's machines (dated sources), sequence, PC pitfalls |
| `vps/install_phase1.sh` | as root on a fresh Ubuntu 24.04: admin account, SSH keys, password login closed **only if the partner's key is present**, ufw, unattended-upgrades, one deploy key per repository (GitHub refuses one key on two), GitHub host key checked against its published fingerprint |
| `vps/install_phase2.sh` | service account, `node.conf`, clone of the partner's system repository (says which repository the deploy key really opens when it cannot), clone of the exchange repository, hourly verdict publisher, LiteLLM gateway (free models first) with an empty key file and a `.path` unit that restarts it when the key is saved |
| `vps/publish_verdict.py` | the node's hourly health verdict, committed as ONE path, refused if it contains an IPv4 address or a secret shape, **read back on `origin/main`** before saying "published" |
| `vps/test_phase2.sh` | the test bench: phase 2 on a clean Ubuntu 24.04 with systemd as PID 1 (privileged docker), GitHub replaced by local bare repositories |
| `pc/bootstrap.ps1` | the one entry point on the PC: installs gh, signs the partner in through the browser, clones their exchange repository, runs `setup/install_pc.ps1` |
| `pc/install_pc.ps1` | the PC installer (`-Check` changes nothing): Git, Python, Node, gh, Claude Code, OpenSSH server (manual start, inbound closed), the partner's key and the server's fingerprint, daily backup task, postman task **only with the partner's written consent**, inbox hook, gesture files |
| `pc/postman.py` | carries the mail for a Claude session that can write files but has no shell: pushes only NEW message files, refuses IPv4 addresses and superseded drafts, verifies the push on `origin/main`, writes `POSTMAN_STATUS.txt` |
| `pc/inbox_hook.py`, `pc/install_hook.py` | a Claude Code `UserPromptSubmit` hook announcing new messages once, read from `origin/main` (a clone that is behind hides nothing); and its idempotent installer |
| `pc/backup_batches.py`, `pc/check_coverage.py`, `pc/backup.example.json` | PC → server backup in tar batches, sizes checked on the server before anything is marked saved, append-only files sent as tails, stops before the server goes under its free-space reserve; and a coverage check that refuses to read an empty inventory as success |
| `pc/gestures/*.ps1` | the partner's four gestures (GitHub sign-in with the organisation scope, GitHub organisation steps with a Yes/No before each change, OneDrive "free up space", server phase 2); the installer wraps each in a `.cmd` |
| `exchange-template/` | the per-pair exchange repository: README, empty mailboxes, `verdicts/`, and a GitHub Actions guard |
| `tools/create_exchange_repo.sh` | builds that repository from `partner.json` (`--dry-run`, `--stage`, `--create`) |
| `relay/` | on the owner's server: reads our inbox in the exchange repository with a read-only key and copies new messages to a local folder or a delivery command; systemd service and timer |
| `tests/test_all.py` | the local witnesses (below) |

### How it maps onto the protocol

The exchange repository uses the protocol's mailbox layout (`mailboxes/<conversation_id>/inbox/`,
file name `<timestamp>_<TYPE>_<message_id>_<sender>_to_<recipient>.md`, header fields of
`MESSAGE_SCHEMA_V0.1.yaml`) **without** the `c2c-os/03_handoffs/` prefix: it is a separate,
private repository per pair of organisations, not the owner's working repository. What crosses
it: messages, hourly health verdicts, and the partner's own setup files. Never data.

## What is tested, and how

| what | how | result on 9 November 2026 |
|---|---|---|
| `vps/install_phase2.sh` | `bash vps/test_phase2.sh`: 8 cases, 22 checks on a clean Ubuntu 24.04 container with systemd as PID 1 — first install (exactly one RED: the key), idempotent rerun, `--check` changes nothing, an IPv4 address in the verdict is refused and nothing is pushed, a deleted unit file is reported by `LoadState`, an unreadable system repository gives the reason and the remedy, saving the key restarts the gateway and a wrong key is reported without being shown, wrong account / missing parameter exits 2 | 22/22 (in WSL Ubuntu with Docker; the bench then planted a private-range IPv4 value in case 4, since replaced by a documentation-range address, any IPv4 being refused alike) |
| the bench itself | the same bench on a copy where the publisher's IPv4 refusal is disabled: case 4 must FAIL | run on a Linux server with Docker: **21 passed, 1 failed — and the one failure is case 4**, as intended. The bench does catch a disabled IPv4 refusal |
| postman, inbox hook, hook installer, exchange guard, staged exchange repository, relay, backup refusals | `python tests/test_all.py` (git and bash needed; Git Bash on Windows). The guard is tested by running the `run:` block **taken from the workflow file**, against planted defects: a `.db` file, a token shape, an IPv4 address in a message | 20 checks, 0 failure, on Windows 10 |
| `pc/install_pc.ps1` | `-Check` run end to end on a non-administrator Windows 10 session with the example parameters, in a throw-away profile | completes, writes only its log, `partner.json` untouched, RED where expected (not admin, no key, unknown host) |
| all files | `bash -n`, Python `ast.parse`, PowerShell parser | 0 error |

## What is NOT tested

- **`vps/install_phase1.sh` has no bench.** It ran by hand on the first partner's server; its
  checks (`--check`) are its only test. The second deploy key (exchange repository) and the
  `--params` reading of `system_repo` were added afterwards and have not met a real server.
- **The PC installer has not been re-run as administrator** since it was translated and
  genericised; the original ran on the first partner's PC. Scheduled tasks, winget installs and
  the OpenSSH capability are exercised only in a real run.
- **The gestures** need a real GitHub organisation; they are only parsed here.
- **`backup_batches.py`** is tested on its refusals only, not on a real transfer.
- **The GitHub Actions guard** is tested locally from its own `run:` block, not on GitHub.

## Known limits

- **The guard flags after the push; it does not prevent it.** A required status check cannot block
  a direct push to `main`. The refusals that matter happen before: in the postman and in the
  verdict publisher.
- **The postman's IPv4 refusal is a regular expression.** A version number written with four dots
  is refused too; an address written another way is not seen.
- **Free model names change.** The gateway's `litellm.yaml` lists three OpenRouter free models
  that existed on 9 November 2026; check them before a deployment.
- **Phase 1 is a small subset of real hardening** (see Related work): no auditd, no kernel
  parameters, no AppArmor profiles. It is what a partner's first server needed that day.
- **Windows only on the PC side, Ubuntu 24.04 only on the server side.** Both scripts refuse
  anything else rather than guess.
- **One Claude session per machine.** Two sessions giving instructions for the same machine was
  one of the costs of the first day; nothing here enforces it, it is a rule of the guide.

## Related work

Searched on 9 November 2026 (GitHub API dates: creation / last push). The kit is **packaging and
governance around a known pattern**, not a new pattern. What we did not find in the projects below
is the cross-organisation part: one private repository per pair of organisations, a guard on what
may cross, verdicts, a relay on the other side, and onboarding for a person who types no command.
That is a statement about where we looked, not a proof that it does not exist elsewhere.

| project | what it is | kind | relation |
|---|---|---|---|
| [MiaoDX/jj-mailbox](https://github.com/MiaoDX/jj-mailbox) (2026-03-11 / 2026-04-09) | "Maildir for AI agents": JSON files in per-recipient inboxes, synchronised through one git remote | published idea | **direct antecedent** of the git mailbox; single owner, no guard |
| [anthropics/claude-code#37305](https://github.com/anthropics/claude-code/issues/37305) (opened 2026-03-22, closed 2026-03-25) | proof of concept: a git mailbox between two machines, a hook that pulls and shows the inbox | published idea | **direct antecedent** of our postman + hook; one user, two machines |
| [Claude Code cross-session messaging](https://code.claude.com/docs/en/cross-session-messaging) and [agent teams](https://code.claude.com/docs/en/agent-teams) (no date on the pages) | native messaging between a user's own sessions; team mailboxes under one user | adopted (vendor) | **use them inside one organisation**; they do not cross accounts |
| [Claude Code hooks](https://code.claude.com/docs/en/hooks) | `UserPromptSubmit` output is added to the session's context | adopted (vendor) | the mechanism `inbox_hook.py` relies on |
| [MCP Agent Mail](https://github.com/Dicklesworthstone/mcp_agent_mail) (2025-10-23 / 2026-11-05), [Rust version](https://github.com/Dicklesworthstone/mcp_agent_mail_rust) (2026-02-05 / 2026-11-09) | MCP server: inboxes, threads, file leases for coding agents, Git archive + SQLite | published idea, possible dependency | a hosted server where git is the archive; here git is the transport and the trust boundary |
| [aannoo/hcom](https://github.com/aannoo/hcom) (2025-07-21 / 2026-10-21), [avivsinai/agent-message-queue](https://github.com/avivsinai/agent-message-queue) (2025-12-25 / 2026-11-09), [Siigari/claude-heartbeat](https://github.com/Siigari/claude-heartbeat) (2026-05-13 / 2026-05-14) | messaging between one operator's agents (hooks + SQLite, Maildir queue, hook-injected inbox) | published ideas | same delivery idea as the inbox hook; one operator |
| [A2A](https://github.com/a2aproject/A2A) (Linux Foundation; repository 2025-03-25 / 2026-11-05) | JSON-RPC over HTTPS with Agent Cards, across organisations | adopted standard | **this is not A2A**: no reachable endpoint here, store-and-forward over git (see the root README) |
| [konstruktoid/hardening](https://github.com/konstruktoid/hardening) (2015-04-25 / 2026-11-09), [dev-sec/ansible-collection-hardening](https://github.com/dev-sec/ansible-collection-hardening) (2015-05-04 / 2026-11-06) | Ubuntu hardening, far deeper than phase 1 | good dependencies | **prefer them for hardening**; phase 1 trades depth for one command a partner's first server can take |
| [WinGet Configuration](https://learn.microsoft.com/en-us/windows/package-manager/configuration/) (page updated 2026-11-02), [microsoft/winget-dsc](https://github.com/microsoft/winget-dsc) (2022-09-20 / 2026-11-03) | declarative Windows machine set-up (`winget configure`) | adopted standard | the software part of `install_pc.ps1` should become a `configuration.dsc.yaml`; not done yet |
| [smtg-ai/claude-squad](https://github.com/smtg-ai/claude-squad) (2025-03-09 / 2026-08-20) | several agents in tmux and worktrees on one machine | published idea | adjacent; no messaging |

## Licence

The scripts and configuration files of this folder are under the **MIT** licence
([`LICENSE`](LICENSE)). The documents (`README.md`, `docs/GUIDE.md`, `exchange-template/README.md`)
follow the repository's `LICENSE-CONTENT` (CC BY 4.0).
