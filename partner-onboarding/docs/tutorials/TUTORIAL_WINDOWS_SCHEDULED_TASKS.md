# Tutorial: Windows scheduled tasks and .cmd files that do not fail silently

Version 1, 29 November 2026. For anyone who runs scripts on a Windows PC from the Task Scheduler, or
hands a `.cmd` file to a person. Three failures of ours, each with its fix and its proof. For ssh
timeouts and Git's ssh, see `TUTORIAL_PC_SSH_AND_BACKUPS.md`.

## 1. Write .cmd and .bat files in CRLF and plain ASCII

`cmd.exe` expects Windows line endings (CRLF). A `.cmd` written with Unix line endings (LF), which
many editors and AI tools produce, is cut in the wrong places: the person sees a series of
"'ec' is not recognized as an internal or external command". Accented letters and typographic quotes
add another problem, because they depend on the console code page.

Write the file from PowerShell, in ASCII:

```
$lines = @('@echo off', 'echo Step 1', 'pause')
[IO.File]::WriteAllText("$env:USERPROFILE\Downloads\STEP.cmd", ($lines -join "`r`n") + "`r`n", [Text.Encoding]::ASCII)
```

Then check it before you announce it: every line ends in CRLF, no byte above 127.

```
$b = [IO.File]::ReadAllBytes("$env:USERPROFILE\Downloads\STEP.cmd")
@($b | Where-Object { $_ -gt 127 }).Count    # must be 0 (the @() matters in PowerShell 5.1)
```

## 2. Close stdin of ssh and scp in scheduled tasks

Under the Task Scheduler (for example started through a hidden `wscript` window), the Windows `scp`
can wait for input on a console that nobody sees. The file arrives, the process never exits, the task
kills it at its time limit, and the run is logged as FAILED.

Fix: close their input, and only their input. In PowerShell, start them through
`System.Diagnostics.ProcessStartInfo` with `RedirectStandardInput = $true`, then call
`$proc.StandardInput.Close()` right after `Start()`; for ssh, also pass `-n`. In Python,
`subprocess.run(..., stdin=subprocess.DEVNULL)`. Our proof: after the fix, a scheduled run sent
164 files (two of them 297 MB and 179 MB) with 0 failures, against 85 failures out of 88 the day before.

## 3. Clean up only your own processes

A task that kills stuck processes (ours does it at start, for its orphans older than 30 minutes)
must kill **only its own**: keep their process ids, or filter on a command line that only your task
uses (a remote folder name, a temporary script name). Never "kill every ssh.exe".

*Our case:* a cleanup that killed every `ssh` and `scp` cut another session's connection to the server
in the middle of its work.

## 4. Measure each step before blaming the network

A task killed at its time limit is not always a network problem. Log the duration of each step. One
of ours was killed because a local `git fetch` before the transfer took up to 321 seconds.

## See also

- `TUTORIAL_PC_SSH_AND_BACKUPS.md`: 25-second ssh timeout, stop when the inventory fails, Git's ssh.
- [ProcessStartInfo.RedirectStandardInput](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.processstartinfo.redirectstandardinput)
