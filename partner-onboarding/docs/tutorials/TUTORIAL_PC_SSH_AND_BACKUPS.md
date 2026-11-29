# Tutorial: ssh from a Windows PC to your server, for backups and scheduled jobs

Version 1, 29 November 2026. For anyone whose Windows PC sends backups or files to a Linux server
over ssh, from the Windows Task Scheduler. Every rule below comes from a real failure on our own PC.

## 1. Rule: an ssh timeout of 25 seconds or more

Use `ConnectTimeout=25` (or more) on every ssh and scp call made by a PC, never less. Keep a
keep-alive too: `ServerAliveInterval=15` and `ServerAliveCountMax=4`.

Why: on a PC connected by Wi-Fi, the ssh handshake to the server is slow by episodes. We measured
4.7 to 7.7 seconds on a normal evening, and up to 31.7 seconds during a bad Wi-Fi episode (5
November 2026). With `ConnectTimeout=8`, our conversation backup failed 85 times out of 88 on
28 November 2026. A timeout that is too short does not make the job faster: it makes it fail.

## 2. Rule: stop the run if the inventory fails

A backup usually starts with one call that asks the server what it already has (the inventory, or
the free space). If that call fails, **stop the whole run** and exit with a distinct code (we use 3).
Do not go on file by file.

Why: when the network is down, going on means two failed ssh calls per file. On 28 November 2026 a
run that did this lasted more than an hour, and blocked the next runs. One failed inventory tells
you the channel is down; the next run will try again.

In this kit:

- `pc_ana/sauvegarde_pc_lots.py` stops with code 3 when the server's free space cannot be read;
- `pc_ana/verifier_couverture.py` stops with code 3 when the remote inventory is empty;
- both use `ConnectTimeout=25` since 29 November 2026.

## 3. Advice: in scheduled tasks, call Git's ssh by its full path

Windows has its own ssh (`C:\Windows\System32\OpenSSH\ssh.exe`, OpenSSH for Windows 9.5). Git for
Windows brings another one (`C:\Program Files\Git\usr\bin\ssh.exe`, OpenSSH 10.3). A scheduled task
that types plain `ssh` or `scp` gets the Windows one.

On our PC, the Windows ssh launched from scheduled tasks was slow until it timed out, while Git's
ssh sent 23 files in 21 seconds. Our measurements of 29 November 2026 are in section 4.

What to do in your own scheduled scripts:

- for ssh and scp, call `C:\Program Files\Git\usr\bin\ssh.exe` and `...\scp.exe` by their full path;
- for git over ssh, set `GIT_SSH_COMMAND` to the full path of Git's ssh, with the same options:
  `"C:/Program Files/Git/usr/bin/ssh.exe" -o BatchMode=yes -o ConnectTimeout=25`;
- check first that the file exists; if it does not, fall back to plain `ssh` and write it in the log.

Git's ssh reads the same `~/.ssh/config` and the same keys, so your server alias keeps working.

## 4. Measurements on our PC (29 November 2026)

Measured from PowerShell (a native Windows process, as in a scheduled task), to our server over the
tailnet, PC on Wi-Fi:

| test | Windows ssh (9.5) | Git ssh (10.3) |
|---|---|---|
| 5 handshakes (`ssh ... true`) | 7.4 / 3.4 / 4.3 / 3.9 / 5.3 s (median 4.3) | 3.1 / 3.6 / 3.8 / 2.3 / 2.3 s (median 3.1) |
| send 2 MB by scp, twice | 6.0 / 9.3 s | 5.4 / 8.4 s |

All calls succeeded here. The gap grows in bad Wi-Fi episodes and in scheduled tasks: on
5 November 2026 the Windows ssh took 9.8 to 31.7 seconds from PowerShell, while the same handshake
took about 1.5 seconds from Git Bash. On 28 November 2026 our two PC backups failed from scheduled
tasks with the Windows ssh, while Git's ssh sent 23 files in 21 seconds.

One more lesson from the same day: a job killed with code 124 is not always an ssh problem. Our
"hand-over" task was killed because a local `git fetch` before it took 30 to 321 seconds and used
up its time budget. Measure each step before you blame the network.

## 5. How to check your own PC

From a PowerShell window, time five handshakes with each binary:

```
$W='C:\Windows\System32\OpenSSH\ssh.exe'; $G='C:\Program Files\Git\usr\bin\ssh.exe'
foreach($i in 1..5){ foreach($b in $W,$G){ (Measure-Command { & $b -n -o BatchMode=yes -o ConnectTimeout=25 my-server true }).TotalSeconds } }
```

Replace `my-server` with your alias. Then do the same from a scheduled task that writes each line to
a file as soon as it is measured: the difference shows up only there.
