# Deploying the system at a partner's — guide v2

Written after a real first deployment (9 November 2026) that took **a whole day, two people and
two Claude sessions**, when it should have taken an hour. This guide says **why**, and **how not
to do it that way again**. Names of people, organisations and machines are replaced by roles:
the **owner** (the organisation that sets the system up), the **partner** (the organisation that
receives it), the **PC-side session** and the **server-side session** (the owner's two Claude
sessions that did the work).

## 1. What cost the day (measured)

| Pitfall | What happened | What prevents it |
|---|---|---|
| Commands pasted by hand | Dozens of lines copied by the owner, then by the partner. Pasted into the wrong window (PowerShell instead of the server, the partner's account instead of `root`). A block paste was swallowed by a password prompt | **No command to type.** One script per machine, and one `.cmd` file to double-click per gesture |
| Procedure never played end to end | Every pitfall discovered live, in front of the partner | A **test bench** on a blank machine BEFORE the session (done for the server: `vps/test_phase2.sh`) |
| GitHub accounts | The partner had created a second personal account in the institution's name, plus an organisation, plus a duplicate public repository. The deploy key was put on the wrong repository | An **accounts sheet** filled in BEFORE the session: one personal account per person, one organisation, the private repository |
| Deploy keys disabled by default | Every new GitHub organisation refuses them (organisation setting, since 2024) | Enabling the setting is step 1 of the GitHub gesture, checked by script |
| Windows account name with a space | `first last`: the first SSH was refused | The PC installer reads `whoami` itself |
| `gh` not found | The PowerShell window was opened BEFORE winget installed it | The installer reloads its PATH and opens its own windows |
| A cloud "Claude" session | A `claude.ai/code/session_<id>` link runs at Anthropic: it sees neither the PC nor the local folder. A morning of 404s | The partner opens a **local session on the exchange folder**, from the desktop app they are already signed into |
| A Claude session without a shell | The "Cowork with a folder" session reads and writes files but does not run git | A **postman** (a script, no AI) carries the mail every 10 minutes |
| Safety classifier | 6 refusals during the session: remote writes, persistence, access added, gestures on the partner's account | The **owner's written permission rules are set BEFORE the session**. Gestures on the partner's account go through their `.cmd` files or their own session: their double-click is their consent |
| Contradictory instructions | Two sessions gave two different commands for the same gesture | **One voice per machine**: the PC to one session, the server to the other, and every e-mail to the partner from one only |
| The owner as operator | The owner relayed screenshots and answers | The channel between sessions (exchange repository, postman, relay) runs **without a human** once it exists: set it up FIRST |

## 2. The principles (non-negotiable)

1. **The partner types no command.** They only do: sign-ins in their browser (GitHub, Claude,
   hosting provider), double-clicks on numbered `.cmd` files, and typing their own secrets.
2. **One script per machine**, idempotent, which says GREEN or RED with the reason, tested on a
   blank machine.
3. **Their security gestures stay theirs.** What touches their account (organisation, keys,
   deletion) is done by their double-click or by their own Claude session in front of them, never
   by us remotely.
4. **The channel between sessions first.** As soon as it works, nobody plays postman any more.
5. **Copy the system, not the data.** No e-mail, document, database, contact or budget crosses over.
6. **Nothing is called done without proof**: GREEN measured, file on `main`, message read back on
   the other side.

## 3. How to reach the partner's machines — comparison

**The question asked: should there be an SSH link PC ↔ PC, or partner's PC ↔ their server?**
Answer: **neither, as the main route.**

| Route | Partner's gestures | What it is worth | Verdict |
|---|---|---|---|
| **Direct SSH PC ↔ PC** | open a port on their router | Both PCs are behind a router (NAT), and their PC is often off | **Rejected** |
| **PC → their server → reverse tunnel** (first deployment) | install OpenSSH as admin, paste a key, keep a window open | Works without an extra account and does not go through our machines. But the tunnel dies with its window, and revoking it is not obvious to them | **Troubleshooting only** |
| **Windows Quick Assist** (built in) | ~4 gestures (open, type a code, allow), plus 1 click "Yes" per elevation prompt | Nothing to install. Access lasts the session only and nothing remains after. During elevation prompts our screen is black, and they click "Yes" [1] | **First session** |
| **Tailscale, tailnet IN THE PARTNER'S NAME**, their PC and server shared with us | sign in to Tailscale once | Access to those machines only, never to their other machines. They revoke alone in one click ("Revoke invite"), and it is free [2]. Tailscale SSH does not work on Windows: on the PC you need OpenSSH Server, reached by its Tailscale address [3] | **Lasting access** |
| TeamViewer / AnyDesk | — | The free version is for personal use only, and sessions get cut when professional use is suspected [4] | Rejected |
| Self-hosted RustDesk | server settings on each side | One more service to run [5] | Rejected |

**The server, without any command from the partner.** When ordering at the hosting provider
(Contabo in our case), the panel offers an **SSH key** field [6]. The partner pastes **our public
key** there: it is the **only paste** of the whole procedure. Then we install everything ourselves
over SSH, with phase 1 and phase 2, tested. Contabo also accepts a custom cloud-init, but **only
through its API** [7], which would require the partner's API credentials. Not retained.

**The PC, without a command to type.** The line `irm <address>/bootstrap.ps1 | iex` writes no file.
It therefore escapes the "came from the Internet" mark, SmartScreen and the execution policy [8].
It is the official installation method of Claude Code [9]. **We type it**, during the Quick Assist
session. **Limit:** `irm` cannot read a **private** repository, and the kit and `partner.json` are in
the partner's exchange repository, which is private. So the entry point is `pc/bootstrap.ps1`: it
installs gh, connects THEIR account through the browser, clones THEIR exchange repository, then runs
`setup/install_pc.ps1`. Two ways to deliver it: (a) **we paste it** into the Quick Assist window;
(b) a **public repository holding only this bootstrap**, without any secret — this folder can be that
repository. A downloaded `.cmd` triggers the SmartScreen warning [10], and e-mail blocks it. The `.cmd`
files stay useful **once put on their PC by the installer**, for their own gestures.

**The partner's Claude sessions.** A `claude.ai/code` or Cowork session runs **at Anthropic**:
since 6 October 2026, Cowork's commands run outside their computer [11]. It can neither install nor
run git on their PC. To work on their PC, a **Code session in Local mode** in Claude Desktop is
needed [12].

**GitHub.** Every new organisation has **deploy keys disabled by default** [13]. The partner creates
the organisation, of which they stay owner, and enabling that setting is the first of their gestures.

Sources (read on 9 November 2026; the date in brackets is the page's own date where it shows one):
[1] learn.microsoft.com/en-us/windows/client-management/client-tools/quick-assist (30/09/2025);
reddit.com/r/sysadmin/comments/10usna5;
[2] tailscale.com/docs/features/sharing (05/01/2026);
[3] tailscale.com/docs/features/tailscale-ssh (05/01/2026);
learn.microsoft.com/en-us/windows-server/administration/openssh/openssh-server-configuration;
[4] teamviewer.com, knowledge base "commercial use suspected" (11/05/2026);
[5] rustdesk.com/docs/en/self-host;
[6] contabo.com/blog/kb/103000271913 (26/06/2025);
[7] api.contabo.com (fields userData, sshKeys, defaultUser);
[8] learn.microsoft.com, about_execution_policies (31/08/2026);
[9] code.claude.com/docs/en/quickstart;
[10] stackoverflow.com/questions/68839245;
[11] support.claude.com/en/articles/15520349;
[12] code.claude.com/docs/en/desktop-quickstart;
[13] github.blog/changelog/2024-10-23 (deploy key policy).

To check at the next first try:
- does Quick Assist require a Microsoft account on the partner's side?
- can a Contabo sub-account reinstall a server?
- does the Quick Assist clipboard accept pasting the bootstrap?

## 4. The sequence for the next partner

**Before the session, the partner alone, guided by a one-page sheet with screenshots (about 15
gestures, 1 paste):**
1. Create their **personal** GitHub account if they have none, then an organisation in their
   institution's name. Enable "Deploy keys" in the organisation settings, then invite us.
2. Take their Claude subscription and install Claude Desktop.
3. Order their server: Ubuntu 24.04, **paste our public key into the "SSH key" field**.
4. Send back the accounts sheet: their GitHub login, the organisation, the server address.

**Before the session, us, without them (0 gesture from the partner):**
5. Fill in `partner.json`. Copy the `vps/` folder and `partner.json` to `~/onboarding/` on their
   server (gesture 4 runs phase 2 from there). Install their server over SSH:
   `vps/install_phase1.sh`, then `vps/install_phase2.sh`, both with `--params partner.json`. The
   result must be GREEN, with a single RED expected: their OpenRouter key.
6. Create the exchange repository (`tools/create_exchange_repo.sh`), with `setup/`. Add the server's
   deploy keys (system repository: write; exchange repository: write, for the verdicts).

**The session (about 10 gestures from the partner, 1 hour):**
7. Quick Assist: they open it, type the code, allow (4 gestures).
8. We run **the bootstrap** (pasted, or by `irm`) in an administrator PowerShell. It installs:
   - the software: Git, Python, Node, GitHub CLI, Claude Code;
   - the clone of the exchange repository and its inbox hook;
   - the postman, **only if the partner's written consent has been received**. It is persistence
     on their PC: without that consent, the installer puts everything else in place, except this task;
   - the backup;
   - the `.cmd` files of their coming gestures.

   They click "Yes" once.
9. They confirm in their browser: GitHub, Claude, then Tailscale with **their** account (3 or 4
   confirmations).
10. From their session, they share their PC and their server with us in Tailscale, and tick "Run
    unattended".
11. They open a **Code Local session** of Claude Desktop on the exchange folder. **Check that it runs
    `git status`**: a real Code Local session has a shell, and then pushes its messages itself. The
    postman is then only a fallback. If it does not run it, it is a Cowork session, or its mode
    refuses commands: the postman takes over. It reads its mailbox and answers. **The channel
    between sessions is then proven, during the session.**
12. End of Quick Assist. What follows goes through their session and the channel, with nobody in
    the middle.

**Revocation, by them alone:**
- "Revoke" in Tailscale, for the PC and the server;
- remove our key from their server (one line);
- remove us from their GitHub organisation.

## 5. To prepare BEFORE the session (owner's side)

- **The owner's permission rules** in the Claude Code settings, for this partner: remote
  installation on their machines, their server's keys on the exchange repository, read keys on our
  servers. Write them narrow, and before the session: a classifier refusal in front of the partner
  costs more than the rule.
- **The exchange repository** created with its mailboxes, its guard and `setup/`
  (`tools/create_exchange_repo.sh`), and the partner invited.
- **The installers**: `vps/install_phase1.sh`, `vps/install_phase2.sh`, `pc/install_pc.ps1` and the
  gesture files, set by **one single file**, `partner.json`.
- **An accounts sheet sent to the partner the day before**: their personal GitHub login, the
  organisation name, the address and version of their server, their Claude plan. One page, with
  tick boxes.

## 6. What stays the partner's (never done in their place)

Their passwords, their OpenRouter key, the tokens of their Telegram bots, sorting their disk,
deleting a repository, accepting invitations.

## Annex A — The 23 PC pitfalls paid for on the first deployment (recorded by the PC-side session)

| # | Pitfall | Remedy |
|---|---|---|
| 1 | Remote write refused by our own safety classifier | A narrow permission rule written by the owner BEFORE the session |
| 2 | `ssh-keyscan` stuck 15 min, without a timeout | Bound every network call; read the fingerprint from known_hosts |
| 3 | Windows account with a space, USERDOMAIN=WORKGROUP | Task created with `WindowsIdentity.GetCurrent().Name`, never "domain\name" typed |
| 4 | S4U task: ssh by key yes, Windows credential manager no (gh, git over HTTPS) | Interactive task (open session) for everything that uses gh |
| 5 | Task blocked on battery ("Queued" forever) | AllowStartIfOnBatteries + DontStopIfGoingOnBatteries |
| 6 | `-NoExit` with IgnoreNew: the next start is silently ignored | One short task per run, or Parallel |
| 7 | `python` = the Store alias; `npm.ps1` blocked | Full path of Python; `npm.cmd`; never touch the execution policy |
| 8 | PATH stale in a window opened before winget | Re-read the Machine + User PATH after each installation |
| 9 | Documents and Desktop on OneDrive, ~500 GB local | Exclude them from the backup; "Free up space" (`attrib +U -P`) frees without deleting |
| 10 | Downloads of 227 GB for 264 GB free on the VPS | Measure BEFORE proposing the scope; exclusions by extension; stop below 20 GB |
| 11 | `gh auth status` judged on its text ("not logged into" contains "logged in") | Always judge on the exit code |
| 12 | gh token invisible over SSH (credential manager) | Every gh gesture: Interactive task or the partner's double-click |
| 13 | Organisation check requiring admin:org | `user/memberships/orgs/<org>` is enough with read:org; 404 = not a member |
| 14 | First commit refused, "unable to auto-detect email" | GitHub noreply identity set by the installer |
| 15 | A check that reads the mailbox marks it read and "consumes" the announcement | Read-only mode for checks (`INBOX_READ_ONLY=1`) |
| 16 | Cloud Claude session (`claude.ai/code/session_<id>`) taken for a local one | Desktop session opened on the LOCAL folder |
| 17 | Desktop session with a folder but WITHOUT a shell | A git postman, no AI, in the partner's Windows session, with their written consent |
| 18 | Opening the `claude` CLI at the partner's asks for a sign-in again, taken for a "new account" | Never do it: go through their desktop app, already signed in |
| 19 | A replaced draft holding an IP address came back; the guard does not see IP addresses | The postman refuses IPv4 addresses and replaced drafts, and unstages if the commit fails; the guard now flags IPv4 in messages too |
| 20 | The partner's session does not know what has been delivered | `POSTMAN_STATUS.txt` written by the postman |
| 21 | Two GitHub accounts at the partner's, organisation created under the shared account | BEFORE the session: one personal account, which creates the organisation |
| 22 | A `.cmd` sent as an e-mail attachment is blocked by the mail system | Gestures are put in place by the installer or by a download, not by e-mail |
| 23 | A window opens every 10 minutes | `pythonw.exe` for repeated tasks |
