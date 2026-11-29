# Tutorial: keeping keys out of logs, and public pages under a small account

Version 1, 29 November 2026. For whoever administers your server. Each point comes from our own
security audit of 29 November 2026. None of them needs new software.

## 1. No shell tracing around a file of secrets

`bash -x` (or `set -x`) prints every line it runs, including `KEY=value` when a script reads an
environment file. One of our alert scripts, started once with `-x` for debugging, wrote every key of
its environment file into its log.

In every script that reads secrets, switch tracing off first, and again in the sub-shell that reads
the file:

```
{ set +x; } 2>/dev/null
. /etc/myapp/secrets.env
```

## 2. Logs are not for everyone

Logs often hold what you did not mean to write. Make them readable by the service and the
administrators only: files mode 640, owner the service account, group `adm`. Check with
`find /var/log -type f -perm -o+r` and correct what appears.

## 3. Configuration files with keys: mode 600

A configuration that contains a key or a password is mode 600 (or 640 with a dedicated group),
owned by root or by the service account. Nothing under `/etc` that holds a key is readable by others:
`sudo find /etc /opt /srv -type f -perm -o+r -exec grep -lE '(KEY|TOKEN|PASSWORD|SECRET)=' {} +`
lists the candidates.

## 4. A page open to the Internet runs under its own small account

A web application that the Internet can reach runs under a dedicated system account: no login shell,
no sudo, write access only to the folders it needs. With systemd:

```
[Service]
User=mywebapp
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/srv/mywebapp/data
NoNewPrivileges=true
CapabilityBoundingSet=
```

Then prove it, do not assume it: the process runs under that account (`ps -o user= -p <pid>`), the
public page answers, a wrong token gets 404, a private page gets 401, and the journal shows no
permission error.

*Our case:* a public web application ran under an administrator account with full sudo. It now runs
under its own account, with read access to a single token file granted by ACL.

## 5. Never read a key file in full

To check a key file, print the names and the length of each value, never the values
(`AGENT_RELIABILITY_RULES.md`, rule 6). Never pass a secret on a command line: it shows in the
process list and in the shell history.

## See also

- `AGENT_RELIABILITY_RULES.md`, rules 6 and 14.
- `TUTORIAL_PUBLISHING_SAFELY.md`: what to check before anything leaves your server.
- [systemd.exec, sandboxing](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html)
