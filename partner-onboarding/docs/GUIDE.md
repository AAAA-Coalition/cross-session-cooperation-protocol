# Deploying the system at a partner's — guide v4

Written after a real first deployment (9 and 10 November 2026) that took **a day and a half, two
people and two Claude sessions**, when it should have taken an hour. Version 4 puts the simplest
sequence first, on one screen; then the why; then, in two annexes, **every pitfall paid for, dated,
with the fix that worked and where it is now enforced**.

Names of people, organisations and machines are replaced by roles: the **owner** (the organisation
that sets the system up), the **partner** (the organisation that receives it; the first one is
called "the first partner" here), the **PC-side session** and the **server-side session** (the
owner's two Claude sessions that did the work), and the **partner's session** (the partner's own
Claude session).

## 0. The simplest sequence (one screen)

**Before the session — the owner, without the partner.**
1. An **accounts sheet** (one page) is sent the day before and comes back filled in: ONE personal
   GitHub account, **owner** of the organisation, "Allow deploy keys" ticked; an Ubuntu 24.04 server
   ordered with **our public key** pasted into the provider's SSH key field (the only paste of the
   whole procedure); their Claude plan; their PC.
2. The owner's **written permission rules** for this partner are set in the Claude Code settings.
3. A **tag** for this partner exists in the owner's tailnet access policy (port 22 only).
4. `partner.json` is filled in; the exchange repository and the kit are created; **everything is
   replayed on a blank machine** (the one-gesture server installer passed its bench 58/58 and 10/10).

**The PC — double-clicks, nothing to type.** The PC installer puts numbered `.cmd` files in their
Downloads folder. Order: **join the owner's network**, **permanent fallback link**, **OneDrive
"online only"**, then **GitHub steps** (by them, Yes/No before each change), **index my documents**
(their consent), **connect Claude Code on my server** (with THEIR account). Every gesture can be
replayed, in any order, and moves to a `done` folder once done.

**The server — ONE gesture.** `sudo bash ~/install_all_server.sh`, started from a `.cmd` on their
screen. They type **one** password. Four steps, each GREEN or RED, then a final table:
1. close Docker-published ports (web UI, local model server) to the internet;
2. phase 2: the node, the gateway, the hourly verdict, entry into the private network, local monitors;
3. phase 3: the account and the Claude Code session on the server;
4. the partner's agents, on **local Ollama models** (OpenRouter is optional: never RED).

It refuses to start while another installer runs. A step not delivered yet is "not yet delivered",
not RED.

**Then — their session guides their human.** The partner's session reads its mailbox (a Claude
Desktop scheduled task set on **day 1**, at most every hour). When a gesture is needed, it writes a
`.cmd` itself, its human double-clicks, it reads the output. The owner measures over the tailnet.

| Who | Does what |
|---|---|
| **The partner** | browser sign-ins, double-clicks, "Yes", their own secrets, their consent |
| **The partner's session** | explains, writes the `.cmd` files, reads a screen back as text, **gives written consent for network entry** |
| **Server-side session** | drops the one-hour enrolment key on THEIR server right before the network gesture; triggers their postman after an urgent message; measures every proof |
| **PC-side session** | PC installer, gestures, postman; the only voice towards the PC |
| **The owner (human)** | permission rules, BEFORE; decisions as **tick boxes**. **Never** the relay of a click at the partner's |

**Never ours:** their passwords, tokens, OpenRouter key, security gestures on THEIR GitHub account,
deleting a repository, sorting their disk, accepting invitations, indexing their documents.

## 1. What it cost (9 and 10 November, measured)

### 1.1 Day one

| Pitfall | What happened | What prevents it |
|---|---|---|
| Commands pasted by hand | Dozens of lines copied by the owner, then by the partner. Pasted into the wrong window (PowerShell instead of the server, the partner's account instead of `root`). A block paste was swallowed by a password prompt | **No command to type.** One script per machine, and one `.cmd` file to double-click per gesture |
| Procedure never played end to end | Every pitfall discovered live, in front of the partner | A **test bench** on a blank machine BEFORE the session |
| GitHub accounts | The partner had created a second account in the institution's name, plus an organisation, plus a duplicate public repository. The deploy key was put on the wrong repository | An **accounts sheet** filled in BEFORE the session |
| Deploy keys disabled by default | Every new GitHub organisation refuses them (since 2024) | Enabling the setting is step 1 of the GitHub gesture, checked by script |
| Windows account name with a space | `first last`: the first SSH was refused | The PC installer reads `whoami` itself |
| `gh` not found | The PowerShell window was opened BEFORE winget installed it | The installer reloads its PATH and opens its own windows |
| A cloud "Claude" session | A `claude.ai/code/session_<id>` link runs at Anthropic: it sees neither the PC nor the local folder. A morning of 404s | A **local session on the exchange folder**, from the desktop app they are already signed into |
| A Claude session without a shell | "Cowork with a folder" reads and writes files but does not run git | A **postman** (a script, no AI) carries the mail every 10 minutes |
| Safety classifier | 6 refusals: remote writes, persistence, access added, gestures on the partner's account | The owner's **written permission rules set BEFORE the session**; gestures on the partner's account go through their `.cmd` files or their own session |
| Contradictory instructions | Two sessions gave two different commands for the same gesture | **One voice per machine**, and every e-mail to the partner from one session only |
| The owner as operator | The owner relayed screenshots and answers | The channel between sessions runs **without a human** once it exists: set it up FIRST |

### 1.2 Day two

| Pitfall | What happened | Fix |
|---|---|---|
| **Access lost overnight** | The reverse tunnel was held by an open window. The PC went to sleep in the evening: no access the next morning, an hour waiting for the partner to paste a line | **The PC joins the OWNER's tailnet** with a per-partner tag, port 22 only from the owner's nodes. The enrolment key is single-use, valid 1 hour, dropped by us on **the partner's own server** and fetched by the gesture: nothing to paste. A scheduled task reopens the old tunnel as a fallback |
| **Backup cut by sleep** | Started in the evening, cut 30 min later, and nothing restarted it: `StartWhenAvailable` only covers a **missed** start, not an **interrupted** run | Also triggered at logon and unlock, `IgnoreNew` against duplicates |
| **Deploy key "already in use"** | The key was still bound to a **deleted duplicate** repository. `ssh -T` greeted that repository, `git ls-remote` said "not found". Two guessed diagnoses, both wrong | **A new key per repository**, titled with the repository's name. If `ssh -T` greets another repository, generate a new key (1 min) |
| **Two GitHub accounts** | One personal, one institutional owning the organisation; the personal one was not a member (404). Two runs of the sign-in gesture invalidated the `gh` token | The accounts sheet. Never rerun a gesture in a loop: read its log first |
| **Gesture run before the go-ahead** | The server gesture ran with an old phase 2: the server stayed out of the network | Every gesture is **safe in any order** and replayable; phase 2 now joins the network itself |
| **"Finished" without saying so** | `pip install litellm` installed nothing. The service restarted 46 times (203/EXEC) and the screen said nothing | Phase 2 is **RED when the binary is missing**, with pip's output shown |
| **Cluttered Downloads** | The partner no longer knew which `.cmd` was done | A done gesture **moves** to `gestures\done` |
| **Slow mail to their session** | The postman only runs every 10 min | After an urgent message, we trigger their postman over the tailnet |
| **Their session only answers when prompted** | A Desktop session without a shell reads its mailbox only when its human talks to it | A **Claude Desktop scheduled task**, set on day 1 (minimum interval: 1 hour) |
| **Code tab "not clickable"** | The `</>` icon did not react. Half an hour of relayed clicks. The log said `cu lock: held`: the session was driving the computer, and **that lock blocks clicks in Desktop** | Diagnose from `%LOCALAPPDATA%\Claude\logs\main.log` (`[CCD]`, `cu lock` lines), without a relay. Release the lock (Stop on "Claude is using your computer"), or skip the tab: the session writes a `.cmd` |
| **Ports open to the internet** | The web UI and the local model server answered from outside, with ufw active | Docker bypasses ufw: the server gesture closes them first |
| **The owner as operator, again** | Screenshots and "is it done?" went through the owner | Ask **their session** to read the screen back as text; measure ourselves over the tailnet |

**The rule that sums it up:** observe before guessing. One photo settled what two hypotheses had missed.

## 2. The principles (non-negotiable)

1. **The partner types no command.** Browser sign-ins, double-clicks on numbered `.cmd` files, their own secrets. Nothing else.
2. **One script per machine**, idempotent, GREEN or RED with the reason, tested on a blank machine.
3. **Their security gestures stay theirs.** Their account is touched by their double-click or their own session in front of them, never by us remotely.
4. **The channel between sessions first.** As soon as it works, nobody plays postman any more.
5. **Copy the system, not the data.** No e-mail, document, database, contact or budget crosses over.
6. **Nothing is called done without proof**: GREEN measured, file on `main`, message read back on the other side, setting measured from another machine.
7. **All monitoring runs on a server, never on a PC.** The partner publishes their state; the owner's server reads it and alerts when it is silent or red. A monitor moved to a server is **disabled on the PC** the same day.
8. **The owner is never the relay of a click at the partner's.** Their session guides their human; otherwise a `.cmd` they double-click; on the server, their server session.
9. **A decision for the owner is asked as tick boxes**, one question per decision, the recommended option first. Never buried in a report. And never "! command" in Claude Desktop: a `.cmd` in their Downloads.
10. **Written consent.** A machine joining the owner's network, the postman (persistence) and the indexing of their documents need written consent: their double-click plus "Yes", or a message from their session in the exchange repository.

## 3. How to reach the partner's machines — comparison

**The question asked: should there be an SSH link PC ↔ PC, or partner's PC ↔ their server?**
Answer: **neither, as the main route.** Since day two: **the owner's tailnet, one tag per partner, port 22 only.**

| Route | Partner's gestures | What it is worth | Verdict |
|---|---|---|---|
| **Direct SSH PC ↔ PC** | open a port on their router | Both PCs are behind a router (NAT), and their PC is often off | **Rejected** |
| **PC → their server → reverse tunnel** (first deployment) | install OpenSSH as admin, paste a key, keep a window open | Works without an extra account and does not go through our machines. But the tunnel dies with its window, and revoking it is not obvious to them | **Troubleshooting only** |
| **Windows Quick Assist** (built in) | ~4 gestures (open, type a code, allow), plus 1 click "Yes" per elevation prompt | Nothing to install. Access lasts the session only and nothing remains after. During elevation prompts our screen is black, and they click "Yes" [1] | **First session** |
| **Tailscale, the OWNER's tailnet, one tag per partner** (decided on day two; replaces "a tailnet in the partner's name" of v2) | one double-click and "Yes" | A system service: reconnects by itself. The access policy opens port 22 only, from the owner's machines to theirs; their machines reach neither ours nor another partner's. They disconnect in one click, we remove their machines in one click [2]. Tailscale SSH does not work on Windows: on the PC you need OpenSSH Server, reached by its Tailscale address [3] | **Lasting access** |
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

## 4. The detailed sequence

### 4.1 The PC gestures

Each gesture writes one line to a setup log that we read remotely. Names, server alias, task and tag
come from `partner.json`. In this folder, `pc/gestures/` holds the GitHub, OneDrive and phase-2
gestures; the network, fallback-link, indexing and server-sign-in gestures are not published here yet.

| Order | Gesture | What it does | Proof WE measure |
|---|---|---|---|
| 0 | (first session) Quick Assist + bootstrap | PC installer: software, clone, backup, `.cmd` files; postman **only** with written consent | `ssh` to their PC answers |
| 1 | **Join the owner's network** — FIRST | Tailscale + enrolment key fetched from THEIR server (nothing to paste), sshd automatic, port 22 limited to the tailnet, backup restarted; a check mode changes nothing | `tailscale status` shows `<name>-pc`; `ssh <name>-pc` answers |
| 2 | **Permanent support link** | fallback: a task that reopens the tunnel (boot, logon, unlock, every 5 min) | task present, 4 triggers |
| 3 | **Free up space (OneDrive)** | "online only" (`attrib +U -P`), nothing deleted | free space on C: |
| 4 | **The one server gesture** (replaces the old phase-2 and finish-server gestures) | Docker ports closed, phase 2, phase 3, agents; ONE password | final table GREEN; `<name>-vps` in the tailnet; ports closed seen from outside |
| 5 | **Connect GitHub** (only if `gh` lacks `admin:org`), then **GitHub steps** | owner role checked, "Allow deploy keys", the server's key after a fingerprint comparison, Yes/No before each change | `git ls-remote` from their server returns 0; kit on `main` |
| 6 | **Index my documents** | indexes THEIR documents into THEIR knowledge base on THEIR server; their double-click + YES is their consent, dated in the base | number of documents indexed; nothing leaves their server |
| 7 | **Connect Claude on my server** | they sign Claude Code in on their server with THEIR account (never a new one) | the scheduled round drops its report |
| 8 | **Claude Desktop scheduled task** (day 1) | their session reads its mailbox on its own | an answer arrives without them touching anything |

**Us, between gestures, without them:** drop the one-hour enrolment key on their server **right
before** the network gesture; trigger their postman after each urgent message; check column 4 before
saying "done"; add the partner to the owner's hourly network watch.

**No longer done:** the manual tunnel as working access; a gesture rerun in a loop; a `.cmd` sent by
e-mail or through the exchange repository (refused by its guard: the partner's session writes it in
its own folder).

### 4.2 The server gesture

`sudo bash ~/install_all_server.sh` (not published in this folder yet; bench 58/58 and 10/10):

| Step | What it guarantees |
|---|---|
| 1. close public ports | the web UI and the local model server closed to the internet with `DOCKER-USER` rules; the model server still answers locally |
| 2. phase 2 (`vps/install_phase2.sh` here) | kit, hourly verdict (ignores `systemd-networkd-wait-online`), LiteLLM gateway with its binary measured, private network, local monitors; OpenRouter optional |
| 3. phase 3 | a separate Unix account for the server's Claude session, the knowledge base through a **read-only bind mount**, two scheduled rounds a day in the partner's IANA time zone, a server postman |
| 4. agents | the partner's agents, on local Ollama models |

A RED step does not stop the next ones; exit code 1 if any step is RED; exit code 3 if another
installer is running.

**Revocation, by them alone:** "Disconnect" in Tailscale (or we remove their machines); remove our
key from their server; remove us from their GitHub organisation.

## 5. To prepare BEFORE the session (owner's side)

- [ ] **Accounts sheet** sent the day before, back filled in: one GitHub account, owner, deploy keys allowed; Ubuntu 24.04 with our key; Claude plan; PC.
- [ ] **The owner's permission rules** for this partner, narrow, set before the session; gestures the classifier refuses are planned as partner `.cmd` files.
- [ ] **Tailnet tag** created, access policy limited to tcp:22, **measured** from another machine.
- [ ] **`partner.json`** filled in (the single parameter file), exact IANA time zone, postman consent only with written consent.
- [ ] **Exchange repository** created (`tools/create_exchange_repo.sh`), partner invited; **kit** assembled and checked.
- [ ] **Blank bench** passed: server and a Windows test machine; known pitfalls replayed as witnesses.
- [ ] **Desktop scheduled task** of their session planned for day 1; the Code tab checked on their machine.
- [ ] **Hourly watch** on the owner's server ready, with a human contact.
- [ ] One voice per machine; every e-mail to the partner from one session, the owner in copy.

## 6. What stays the partner's (never done in their place)

Their passwords, their OpenRouter key, the tokens of their Telegram bots, sorting their disk,
deleting a repository, accepting invitations, indexing their documents, signing their Claude
account in on their server.

## Annex A — PC pitfalls (1–23 recorded on day one by the PC-side session, 24–32 on day two)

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
| 24 | Dozens of black console windows on the partner's screen: the postman (pythonw) started git, which opened a console each run | git with `CREATE_NO_WINDOW`; never loop an "Interactive" task that opens a console |
| 25 | Backup crashed after 70 batches on ONE slow ssh (TimeoutExpired while measuring free space) | 3 tries, then -1: the run goes on |
| 26 | The classifier refuses that WE start indexing the partner's documents, even on the owner's order | An indexing gesture: their double-click + YES, consent written into the base |
| 27 | Two Claude packages on the PC: claude.ai (PWA) and Claude Desktop (MSIX) | Desktop's logs are in `%LOCALAPPDATA%\Claude\logs` |
| 28 | Desktop conversations (Chat, Cowork) live in the account, not on the PC: the backup only sees `.claude\projects` (Code sessions) | Export them from the Claude account settings |
| 29 | PC tasks started from a shared, stale working copy never got fixes | Run them from a clean copy reset to `origin/main` |
| 30 | The classifier refuses to MODIFY a scheduled task; a task created as administrator cannot be disabled without elevation | A `.cmd` the PC's human double-clicks, then "Yes" |
| 31 | An automatic session resume wrote a shared status file from a stale copy and erased a report | On wake-up, start again from `origin/main` and publish with a tool that commits without touching the shared working tree |
| 32 | An unmeasured claim about a setting ("port 22 only") was false | Measure from another machine before writing it |

## Annex B — Server, network, GitHub and session pitfalls

| # | Date | Symptom | Cause | Fix that worked | Where it is enforced now |
|---|---|---|---|---|---|
| B1 | 09/11 | Deploy key refused by the organisation | New organisation: deploy keys disabled by default | The owner of the organisation ticks "Allow deploy keys" | GitHub gesture (`pc/gestures/2_GitHub_steps.ps1`); accounts sheet |
| B2 | 09/11 | Key put on the wrong repository | Institutional account + organisation + duplicate public repository | One personal account, owner, one private repository | Accounts sheet |
| B3 | 09/11 | Phase 1: repository name `Org/Org/Repo` | The repository variable doubled the organisation | Prefix only when absent | `vps/install_phase1.sh` |
| B4 | 10/11 | "Key is already in use"; `ssh -T` says "Hi <other repo>", then "Repository not found" | A deploy key serves ONE repository; it was still bound to a deleted duplicate | A new "v2" key, titled with the repository's name | This guide; phase 1 (one key per repository) |
| B5 | 10/11 | "not found" everywhere; two guessed diagnoses, wrong | That message also hides a refusal (organisation without deploy keys, non-member) | Check each name's type through the public API (`/users/<name>`: User or Organization) | Rule (this guide) |
| B6 | 10/11 | `gh` token invalidated | Sign-in gesture rerun twice in a loop | Read the log before rerunning | Rule; every gesture logs |
| B7 | 10/11 | Service restarted 46 times (203/EXEC), silent screen | `pip install litellm` installed nothing | Phase 2 RED when the binary is missing, pip's output shown | Phase 2 |
| B8 | 10/11 | Server out of the private network | Server gesture run before the go-ahead, with an old phase 2 | Gestures idempotent and standalone; phase 2 joins the network itself | Phase 2; the one server gesture |
| B9 | 10/11 | An installer behaves inconsistently mid-run | Script replaced while the partner was running it: bash reads it as it goes | Never overwrite a running script; check with `pgrep -f "[n]ame"` (without the brackets, pgrep finds itself) | The server gesture refuses to start (exit 3) while an installer runs |
| B10 | 10/11 | False "installer running" | `pgrep -f "[i]nstaller_x"` still finds its OWN ssh command when the same line contains the plain name elsewhere (e.g. a `for f in installer_x_phase2 …` loop) | Run the "nothing running" check in a SEPARATE ssh command that contains the name only in bracket form, or use `pgrep -x` on the exact process name | Rule (this guide) |
| B11 | 10/11 | Node RED permanently | `systemd-networkd-wait-online` fails at every boot on these servers, harmlessly | Ignore it in the verdict; any other failure stays RED | Phase 2, bench case 9 |
| B12 | 10/11 | The web UI and the local model server reachable from the internet despite ufw | Docker-published ports bypass ufw | `DOCKER-USER` rules, or publish on loopback only; measure from outside | Step 1 of the server gesture |
| B13 | 10/11 | Owner nodes reached every port of the partner's machines | Access policy v1 too broad | Policy v2: tcp:22 only, measured (22 open; other ports closed) | Tailnet access policy |
| B14 | 10/11 | Access lost overnight | Tunnel held by a window; PC sleep | Tailnet: system service, per-partner tag, single-use 1-hour key dropped on THEIR server | Network gesture; owner's network protocol |
| B15 | 10/11 | Time zone refused, server rounds not scheduled | `Europe/Tirana` is not an IANA name | `Europe/Tirane` | Phase 3 |
| B16 | 10/11 | The server session would have had to walk through the partner's home directory to read their knowledge base | Direct access to the home | **Read-only bind mount**; search opened read-only; knowledge tool on loopback | Phase 3; knowledge base search |
| B17 | 10/11 | Missing OpenRouter key counted RED | The agents run on local Ollama models | OpenRouter optional: "DEGRADED", never RED; a dead local alias stays RED | Phase 2 |
| B18 | 09/11 | Two monitors killed for lack of PC memory | Started in the background of a Claude session | Timers on a server; the partner publishes, the owner's server reads and alerts | Hourly verdict + owner's relay |
| B19 | 10/11 | Six monitors ran twice, on the PC and on the server | Server copy started without disabling the PC copy | Disable on the PC the same day | Owner's task inventory |
| B20 | 10/11 | Their session only answers when its human talks to it | Desktop session without a shell | Claude Desktop scheduled task, minimum 1 hour, set on day 1 | Checklist §5 |
| B21 | 10/11 | Urgent instruction waiting up to 10 min | Postman every 10 min | Trigger their postman remotely over the tailnet | Rule (§4.1) |
| B22 | 10/11 | "! command" given in Claude Desktop, no effect | `!` commands only exist in local terminal sessions | A `.cmd` in Downloads | Principle 9 |
| B23 | 10/11 | Code tab not clickable | Computer-use lock (`cu lock: held`) | Read `main.log`, release the lock, or go through a `.cmd` | This guide |
| B24 | 10/11 | The owner relayed clicks to the partner | No direct route to their human | Their session guides; `.cmd`; server session | Principle 8 |
| B25 | 10/11 | Decisions seen too late | Buried in a report | Tick boxes, one question per decision | Principle 9 |
| B26 | 10/11 | A machine joining the network with no trace of consent | Oral consent only | Written consent from their session, or double-click + "Yes" | Principle 10; postman consent flag in `partner.json` |
| B27 | 10/11 | Two sessions edited the same script; one version erased the other | Nobody had announced the file | Announce the file, wait for "free", adopt rather than write a third version | Session rule |
| B28 | 10/11 | Drifting away from priorities during the deployment | No priority reminder | Re-read priorities every 2 hours | Session hook |
