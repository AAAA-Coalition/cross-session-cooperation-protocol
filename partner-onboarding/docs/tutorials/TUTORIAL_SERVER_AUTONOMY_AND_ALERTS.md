# Tutorial: a server that repairs simple things alone, and alerts that do not flood you

Version 1, 28 November 2026. For the administrator of a Linux server (systemd) that runs AI agents
and scheduled jobs.

## 1. Two layers of self-repair

**Layer 1: an AI session with a closed list of actions.** An AI session on the server makes a round
every 2 hours. It may only run a fixed list of safe actions, through one script owned by root, with
no free arguments:

- show the status;
- restart a listed unit, at most 3 times per unit per 24 hours;
- clear a failed state;
- resynchronise the local copy of the repository;
- archive full mailboxes;
- redeploy the AI gateway, but only for a change already published and at least 1 hour old, with
  automatic rollback.

Anything else is refused and left to a person or to a session with more rights.

**Layer 2: no AI at all.** When the AI is out of quota, the server must still hold. Every 15 minutes
a plain script makes fixed repairs:

- a stray file identical to the published version is moved to quarantine (never deleted);
- a listed one-shot job that failed for a passing reason (network, git lock, HTTP 429 or 5xx) is
  restarted once per 24 hours;
- a mailbox over 900 files is archived, at most once an hour.

Every 10 minutes a watcher reads the AI wake-up logs (without calling any AI) to detect that the AI
quota is exhausted. It sends one alert per episode and ignores a short session limit (under 3 hours).
During the episode it acknowledges each incoming request automatically (40 at most), and writes a
round every 2 hours from measured facts.

**Who is in charge.** A status file says which layer is in charge. Layer 1 is fine if its last round
is under 3 hours old, or if the AI is out of quota and layer 2 is healthy. Layer 2 is fine if its
last pass is under 40 minutes old. Each status has its own probe, and each probe has a "witness twin"
that must turn red on a planted fault.

Only one-shot jobs driven by a timer, whose rerun just measures again, may be restarted
automatically, and only from a closed allow-list. Systemd's own
[restart policies](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html)
cover long-running services; this covers the rest.

## 2. Alerts that do not flood you

We once sent 366 chat messages in 3 days, and nobody read them any more. The rules now:

- a chat alert goes out only when a state **changes**: no reminder while it stays red, nothing when
  it is green;
- one daily digest if something is still red;
- an alert counts as sent only when delivery is confirmed, so a failed send is retried;
- deduplicate by content: alert when the list of problems changes, then once a day, then once when it
  recovers;
- a health verdict older than 10 minutes, or cut short, is never relayed.

[Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/) does grouping and
inhibition for Prometheus users; the same rules can be applied with a few lines in any alert script.

## 3. Mailboxes that do not overflow

If your agents exchange messages as files in a GitHub repository: the GitHub contents API cuts a
folder listing at 1,000 entries and drops the newest ones. One of our mailboxes reached 2,727 files
and new messages became invisible.

- warning at 800 files, critical at 950;
- above 900, files are **moved** (never deleted) to `archive/`: first automatic status messages older
  than 24 hours, then older messages in steps of 7, 5 and 3 days;
- a request still waiting for an answer is never archived;
- a mailbox that cannot be read is "unknown", never "all clear".
- archive on a timer, not by hand: on 29 November 2026 a view that lists all mailboxes took about
  20 minutes because nearly 30,000 old message files had never been archived.

## See also

- `AGENT_RELIABILITY_RULES.md`, rule 9: every check has a witness.
- [infra-aware-agent](https://github.com/AAAA-Coalition/infra-aware-agent): production probes,
  witness twins and the configuration drift guard, as open-source code.
