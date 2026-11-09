# install_pc.ps1 -- installs a partner's Windows PC in ONE go.
#
# Rule learnt the hard way: no more series of commands pasted to a person. One script per
# machine, which does everything and says GREEN / RED with the reason. The person only does the
# browser sign-ins, grouped at the end (GitHub, then Claude).
#
# Usage (ADMINISTRATOR PowerShell, in the kit folder):
#   powershell -ExecutionPolicy Bypass -File install_pc.ps1 [-Params partner.json] [-Check] [-NoSignIn]
#     -Check     : changes NOTHING, only says what is GREEN or RED
#     -NoSignIn  : skips the interactive end (gh auth login)
# The kit folder holds: this script, partner.json, backup_batches.py, check_coverage.py,
# inbox_hook.py, install_hook.py, postman.py and gestures\*.ps1.
#
# Traps of the first deployment replayed here (each one cost time on the first PC):
#   - PATH stale in a window opened BEFORE winget              -> PATH re-read after each install
#   - npm.ps1 blocked by the execution policy                   -> npm.cmd; the policy is never touched
#   - account name with a space ("first last")                  -> task created from WindowsIdentity, never "domain\name" typed
#   - USERDOMAIN = WORKGROUP, wrong for the scheduled task      -> same
#   - Documents and Desktop redirected to OneDrive              -> detected, excluded from the backup, reported
#   - .crdownload files (unfinished downloads)                  -> excluded
#   - ssh-keyscan stuck 15 min without a timeout                -> every network call is bounded
#   - server fingerprint accepted blindly                       -> compared with the one in the parameter file
param(
  [string]$Params = (Join-Path $PSScriptRoot "partner.json"),
  [switch]$Check,
  [switch]$NoSignIn,
  [switch]$OpenClaude
)
$ErrorActionPreference = "Continue"
$Kit = $PSScriptRoot
$Journal = Join-Path $env:USERPROFILE "partner-setup-log.txt"
$Results = New-Object System.Collections.ArrayList

function Note([string]$t) {
  $l = "{0}  [installer{1}] {2}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $(if ($Check) {" check"} else {""}), $t
  Add-Content -Path $Journal -Encoding UTF8 -Value $l
}
function Res([string]$step, [bool]$ok, [string]$reason) {
  [void]$Results.Add([pscustomobject]@{ Step = $step; State = $(if ($ok) {"GREEN"} else {"RED"}); Reason = $reason })
  Note ("{0} : {1} -- {2}" -f $step, $(if ($ok) {"GREEN"} else {"RED"}), $reason)
  Write-Host ("{0,-6} {1} -- {2}" -f $(if ($ok) {"GREEN"} else {"RED"}), $step, $reason) -ForegroundColor $(if ($ok) {"Green"} else {"Red"})
}
function Warn([string]$step, [string]$reason) {
  # WARNING: to do, but it does not protect the next step, so it does not block it.
  [void]$Results.Add([pscustomobject]@{ Step = $step; State = "WARN"; Reason = $reason })
  Note ("{0} : WARNING -- {1}" -f $step, $reason)
  Write-Host ("WARN   {0} -- {1}" -f $step, $reason) -ForegroundColor Yellow
}
function Reload-Path {
  $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
}
function Bounded([string]$exe, [string]$arguments, [int]$seconds) {
  # Runs a program with a timeout; returns @{code; out}. Code -1 = timeout (process killed).
  $o = [IO.Path]::GetTempFileName(); $e = [IO.Path]::GetTempFileName()
  $p = Start-Process -FilePath $exe -ArgumentList $arguments -NoNewWindow -PassThru -RedirectStandardOutput $o -RedirectStandardError $e
  $null = $p.Handle      # without keeping this handle, ExitCode comes back empty (measured)
  $done = $p.WaitForExit($seconds * 1000)
  if (-not $done) { try { $p.Kill() } catch {} }
  $s = ((Get-Content $o -Raw -ErrorAction SilentlyContinue) + (Get-Content $e -Raw -ErrorAction SilentlyContinue))
  Remove-Item $o, $e -ErrorAction SilentlyContinue
  return @{ code = $(if ($done) { $p.ExitCode } else { -1 }); out = "$s".Trim() }
}

Note ("=== start, parameters {0}" -f $Params)

# 0. Prerequisites ----------------------------------------------------------------------
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
Res "administrator" $isAdmin $(if ($isAdmin) {"elevated session"} else {"run PowerShell as administrator again"})
if (-not (Test-Path $Params)) { Res "parameters" $false "file not found: $Params"; exit 1 }
try { $P = Get-Content $Params -Raw -Encoding UTF8 | ConvertFrom-Json } catch { Res "parameters" $false "unreadable JSON: $_"; exit 1 }
$missing = @("partner", "exchange_repo", "identity", "vps", "backup") | Where-Object { -not $P.$_ }
$missing += @("alias", "ip", "user", "ed25519_fingerprint", "backup_dir") | Where-Object { -not $P.vps.$_ } | ForEach-Object { "vps.$_" }
Res "parameters" ($missing.Count -eq 0) $(if ($missing.Count) {"missing key(s): " + ($missing -join ", ")} else {"partner " + $P.partner})
if ($missing.Count -or -not $isAdmin) { if (-not $Check) { exit 1 } }

# 1. Software (winget, then Claude Code through npm.cmd) --------------------------------
Reload-Path
$software = @(
  @{ id = "Git.Git";            cmd = "git" },
  @{ id = "Python.Python.3.12"; cmd = (Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe") },   # "python" alone = the Store alias
  @{ id = "OpenJS.NodeJS.LTS";  cmd = "node" },
  @{ id = "GitHub.cli";         cmd = "gh" })
foreach ($l in $software) {
  $present = [bool](Get-Command $l.cmd -ErrorAction SilentlyContinue)
  if (-not $present -and -not $Check) {
    winget install --id $l.id -e --silent --accept-package-agreements --accept-source-agreements --disable-interactivity | Out-Null
    Note ("winget {0} code {1}" -f $l.id, $LASTEXITCODE)
    Reload-Path
    $present = [bool](Get-Command $l.cmd -ErrorAction SilentlyContinue)
  }
  Res ("software " + $l.id) $present $(if ($present) {(Get-Command $l.cmd).Source} else {"absent after winget"})
}
$Py = Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"
if (-not (Test-Path $Py)) { $Py = Join-Path $env:ProgramFiles "Python312\python.exe" }
Res "real python (not the Store alias)" (Test-Path $Py) $Py
$claude = Join-Path $env:APPDATA "npm\claude.cmd"
if (-not (Test-Path $claude) -and -not $Check -and (Get-Command npm.cmd -ErrorAction SilentlyContinue)) {
  npm.cmd install -g @anthropic-ai/claude-code 2>&1 | Out-Null
  Note "npm.cmd install claude-code code $LASTEXITCODE"
}
Res "Claude Code" (Test-Path $claude) $(if (Test-Path $claude) {(& $claude --version 2>&1 | Out-String).Trim()} else {"absent (npm.cmd)"})

# 2. OpenSSH server: present, MANUAL start, inbound rule DISABLED -----------------------
$cap = Get-WindowsCapability -Online -Name "OpenSSH.Server*" -ErrorAction SilentlyContinue | Select-Object -First 1
if ($cap -and $cap.State -ne "Installed" -and -not $Check) { Add-WindowsCapability -Online -Name $cap.Name | Out-Null }
$svc = Get-Service sshd -ErrorAction SilentlyContinue
if ($svc -and -not $Check) {
  Set-Service sshd -StartupType Manual
  Get-NetFirewallRule -Name "OpenSSH-Server-In-TCP" -ErrorAction SilentlyContinue | Disable-NetFirewallRule
}
$svc = Get-Service sshd -ErrorAction SilentlyContinue
$rule = Get-NetFirewallRule -Name "OpenSSH-Server-In-TCP" -ErrorAction SilentlyContinue
$sshOk = $svc -and $svc.StartType -eq "Manual" -and (-not $rule -or $rule.Enabled -eq "False")
Res "OpenSSH server (manual, inbound closed)" ([bool]$sshOk) $(if ($svc) {"start " + $svc.StartType + ", inbound rule " + $(if ($rule) {$rule.Enabled} else {"absent"})} else {"not installed"})
if ($P.setup_key_pub -and -not $Check) {
  $ak = Join-Path $env:ProgramData "ssh\administrators_authorized_keys"
  if (-not ((Get-Content $ak -ErrorAction SilentlyContinue) -contains $P.setup_key_pub)) {
    Add-Content -Path $ak -Encoding ascii -Value $P.setup_key_pub
    icacls $ak /inheritance:r /grant "Administrators:F" /grant "SYSTEM:F" | Out-Null
    Note "setup key added (administrators_authorized_keys)"
  }
}

# 3. The partner's SSH key, alias and the server's fingerprint ---------------------------
$ssh = Join-Path $env:USERPROFILE ".ssh"
if (-not (Test-Path $ssh) -and -not $Check) { New-Item -ItemType Directory $ssh | Out-Null }
$key = Join-Path $ssh "id_ed25519"
if (-not (Test-Path $key) -and -not $Check) {
  $r = Bounded "ssh-keygen.exe" ("-t ed25519 -N `"`" -q -f `"$key`" -C `"{0}@{1}`"" -f $env:USERNAME.Replace(" ", "_"), $env:COMPUTERNAME) 60
  Note "ssh-keygen code $($r.code)"
}
Res "partner's key" (Test-Path "$key.pub") $(if (Test-Path "$key.pub") {"public: " + (Get-Content "$key.pub")} else {"absent"})
# The only PC -> VPS link (agreed with install_phase1.sh): the public key goes into partner.json,
# key "partner_key_pub". The file is rewritten WITHOUT touching the other keys.
if ((Test-Path "$key.pub") -and -not $Check) {
  $pub = (Get-Content "$key.pub" -Raw).Trim()
  if ($P.partner_key_pub -ne $pub) {
    $P | Add-Member -NotePropertyName partner_key_pub -NotePropertyValue $pub -Force
    $P | ConvertTo-Json -Depth 6 | Set-Content -Path $Params -Encoding ascii
    Note "partner_key_pub written into $Params"
  }
}
if (Test-Path "$key.pub") {
  $inFile = ((Get-Content $Params -Raw | ConvertFrom-Json).partner_key_pub -eq (Get-Content "$key.pub" -Raw).Trim())
  Res "partner_key_pub in the parameters (for the VPS)" $inFile $(if ($inFile) {"up to date: copy $Params to the server before install_phase1.sh"} else {"absent or different"})
}
$cfg = Join-Path $ssh "config"
$block = @("Host " + $P.vps.alias, "    HostName " + $P.vps.ip, "    User " + $P.vps.user,
          "    IdentityFile ~/.ssh/id_ed25519", "    IdentitiesOnly yes", "    ServerAliveInterval 30", "    ConnectTimeout 20", "")
$hasAlias = (Test-Path $cfg) -and ((Get-Content $cfg) -match ("^\s*Host\s+" + [regex]::Escape($P.vps.alias) + "\s*$"))
if (-not $hasAlias -and -not $Check) { Add-Content -Path $cfg -Encoding ascii -Value $block; $hasAlias = $true }
Res ("ssh alias " + $P.vps.alias) ([bool]$hasAlias) $cfg
$kh = Join-Path $ssh "known_hosts"
$read = if (Test-Path $kh) { (Bounded "ssh-keygen.exe" ("-l -F " + $P.vps.ip + " -f `"$kh`"") 20).out } else { "" }
if ($read -notmatch [regex]::Escape($P.vps.ed25519_fingerprint) -and -not $Check) {
  $scan = Bounded "ssh-keyscan.exe" ("-T 15 -t ed25519 " + $P.vps.ip) 30
  $tmp = [IO.Path]::GetTempFileName(); Set-Content $tmp $scan.out -Encoding ascii
  $fp = (Bounded "ssh-keygen.exe" ("-l -f `"$tmp`"") 20).out
  if ($fp -match [regex]::Escape($P.vps.ed25519_fingerprint)) {
    Add-Content -Path $kh -Encoding ascii -Value (Get-Content $tmp | Where-Object { $_ -match "ssh-ed25519" })
    $read = $fp
  } else { Note ("fingerprint READ is different or unreadable: " + $fp) }
  Remove-Item $tmp -ErrorAction SilentlyContinue
}
$fpOk = $read -match [regex]::Escape($P.vps.ed25519_fingerprint)
Res "server fingerprint" $fpOk $(if ($fpOk) {"matches the parameter file"} else {"does NOT match, or unreadable: nothing accepted"})
$t = Bounded "ssh.exe" ("-n -o BatchMode=yes -o ConnectTimeout=20 " + $P.vps.alias + " echo CONNECTION_OK") 60
Res "connection to the server" ($t.out -match "CONNECTION_OK") $(if ($t.out -match "CONNECTION_OK") {"key accepted"} else {"code $($t.code): " + $t.out.Substring(0, [Math]::Min(160, $t.out.Length)) + " (is the public key above on the server?)"})

# 4. Backup kit and scheduled task --------------------------------------------------------
$dk = Join-Path $env:USERPROFILE ("{0}-backup" -f $P.partner)
$files = @("backup_batches.py", "check_coverage.py", "inbox_hook.py", "install_hook.py", "postman.py")
if (-not $Check) {
  New-Item -ItemType Directory -Force $dk | Out-Null
  foreach ($f in $files) { Copy-Item (Join-Path $Kit $f) $dk -Force }
}
# The partner's gestures: no command to type any more. One file per gesture, to double-click in
# order, in their Downloads folder; running it IS their consent.
$gk = Join-Path $Kit "gestures"
if ((Test-Path $gk) -and -not $Check) {
  $gd = Join-Path $dk "gestures"; New-Item -ItemType Directory -Force $gd | Out-Null
  Copy-Item (Join-Path $gk "*.ps1") $gd -Force
  Copy-Item $Params (Join-Path $gd "partner.json") -Force
  $dl = [Environment]::GetFolderPath("UserProfile") + "\Downloads"
  foreach ($g in Get-ChildItem $gd -Filter "*.ps1") {
    $cmd = Join-Path $dl ("{0}_{1}.cmd" -f $P.partner.ToUpper(), $g.BaseName)
    Set-Content -Path $cmd -Encoding ascii -Value @("@echo off", ("powershell -NoProfile -ExecutionPolicy Bypass -File `"{0}`"" -f $g.FullName))
  }
}
if (Test-Path $gk) {
  $n = @(Get-ChildItem ([Environment]::GetFolderPath("UserProfile") + "\Downloads") -Filter ("{0}_*.cmd" -f $P.partner.ToUpper()) -ErrorAction SilentlyContinue).Count
  Res "gestures to double-click (Downloads)" ($n -ge 1) ("{0} file(s) {1}_N_*.cmd" -f $n, $P.partner.ToUpper())
}
$diff = $files | Where-Object { -not (Test-Path (Join-Path $dk $_)) -or ((Get-FileHash (Join-Path $dk $_)).Hash -ne (Get-FileHash (Join-Path $Kit $_)).Hash) }
Res "kit copied" ($diff.Count -eq 0) $(if ($diff.Count) {"absent or different: " + ($diff -join ", ")} else {"$dk, hashes identical to the kit"})
$docs = [Environment]::GetFolderPath("MyDocuments")
$onOneDrive = $docs -match "OneDrive"
$state = "%LOCALAPPDATA%\$($P.partner)-backup"
$profiles = [ordered]@{
  "claude-conversations" = [ordered]@{ source = "~\.claude\projects"; manifest = "$state\conversations-manifest.json"; log = "$state\conversations.log"; remote = $P.vps.backup_dir + "/claude-conversations" }
  "downloads" = [ordered]@{ source = "%USERPROFILE%\Downloads"; manifest = "$state\downloads-manifest.json"; log = "$state\downloads.log"; remote = $P.vps.backup_dir + "/downloads"; exclude_extensions = @($P.backup.exclude_extensions) }
}
if (-not $onOneDrive) {
  $profiles["documents"] = [ordered]@{ source = $docs; manifest = "$state\documents-manifest.json"; log = "$state\documents.log"; remote = $P.vps.backup_dir + "/documents" }
}
Res "Documents" $true $(if ($onOneDrive) {"redirected to OneDrive ($docs): already in the cloud, excluded from the backup"} else {"local: included"})
$conf = Join-Path $dk "backup.json"
if (-not $Check) {
  $reserve = if ($P.vps.free_reserve_gb) { $P.vps.free_reserve_gb } else { 20 }
  [ordered]@{ host = $P.vps.alias; free_reserve_gb = $reserve; batch_dir = "$state\batches"; profiles = $profiles } |
    ConvertTo-Json -Depth 5 | Set-Content -Path $conf -Encoding ascii
  $launcher = Join-Path $dk "run_backup.cmd"
  $lines = @("@echo off", "cd /d `"$dk`"", "echo %date% %time% start>> launcher.log")
  foreach ($name in $profiles.Keys) {
    $lines += "`"$Py`" -I -B backup_batches.py --profile $name>> launcher.log 2>&1"
    $lines += "echo $name code %errorlevel%>> launcher.log"
  }
  $lines += "echo %date% %time% end>> launcher.log"
  Set-Content -Path $launcher -Encoding ascii -Value $lines
}
Res "backup configuration" (Test-Path $conf) ("{0} ; profiles: {1}" -f $conf, ($profiles.Keys -join ", "))
$task = "{0}-PC-Backup" -f $P.partner.ToUpper()
if (-not $Check) {
  $me = [Security.Principal.WindowsIdentity]::GetCurrent().Name      # never "domain\name" typed: spaces, WORKGROUP
  $a = New-ScheduledTaskAction -Execute "cmd.exe" -Argument ("/c `"" + (Join-Path $dk "run_backup.cmd") + "`"") -WorkingDirectory $dk
  $tr = New-ScheduledTaskTrigger -Daily -At $P.backup.time
  $pr = New-ScheduledTaskPrincipal -UserId $me -LogonType S4U -RunLevel Limited
  $st = New-ScheduledTaskSettingsSet -WakeToRun -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 72)
  Register-ScheduledTask -TaskName $task -Action $a -Trigger $tr -Principal $pr -Settings $st -Force | Out-Null
}
$ti = Get-ScheduledTask -TaskName $task -ErrorAction SilentlyContinue
Res ("task " + $task) ([bool]$ti) $(if ($ti) {"next start: " + (Get-ScheduledTaskInfo -TaskName $task).NextRunTime} else {"absent"})
# Postman (carries the messages of the partner's session): persistence on their PC, so ONLY with
# their written consent, noted "postman_consent": "<date and channel>" in partner.json.
# Interactive logon: the Windows credential manager (gh, git over HTTPS) is not available to S4U tasks.
$tp = "{0}-Postman" -f $P.partner.ToUpper()
$exch = Join-Path $env:USERPROFILE ($P.exchange_repo.Split("/")[-1])
if ($P.postman_consent) {
  if (-not $Check) {
    $pyw = Join-Path (Split-Path $Py) "pythonw.exe"   # pythonw: no window popping up every 10 minutes
    $me = [Security.Principal.WindowsIdentity]::GetCurrent().Name
    $a = New-ScheduledTaskAction -Execute $pyw -Argument ("-I -B `"" + (Join-Path $dk "postman.py") + "`" --repo `"" + $exch + "`" --log `"" + (Join-Path $dk "postman.log") + "`"") -WorkingDirectory $dk
    $tr = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 10)
    $pr = New-ScheduledTaskPrincipal -UserId $me -LogonType Interactive -RunLevel Limited
    $st = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 8)
    Register-ScheduledTask -TaskName $tp -Description ("Carries the messages of the exchange repository. No AI. Partner's consent: " + $P.postman_consent) -Action $a -Trigger $tr -Principal $pr -Settings $st -Force | Out-Null
  }
  Res ("task " + $tp) ([bool](Get-ScheduledTask -TaskName $tp -ErrorAction SilentlyContinue)) ("consent: " + $P.postman_consent)
} else {
  Warn ("task " + $tp) "not created: no written consent from the partner (postman_consent in partner.json)"
}

# 5. Browser sign-ins (grouped), clone of the exchange repository, inbox hook --------------
Reload-Path
# The EXIT CODE, never the text: "You are not logged into" contains "logged in"
# and gave a false GREEN on the first PC.
$ghOk = { (Bounded "gh.exe" "auth status" 20).code -eq 0 }
if (-not (& $ghOk) -and -not $Check -and -not $NoSignIn) {
  Write-Host ""
  Write-Host "GITHUB SIGN-IN: a page opens in the browser. Click 'Authorize'." -ForegroundColor Yellow
  gh auth login --hostname github.com --git-protocol https --web
}
$gh = & $ghOk
Res "GitHub (gh auth)" $gh $(if ($gh) {"connected"} else {"not connected: run the script again, or 'gh auth login --web'"})
if ($gh) {
  $rq = Bounded "gh.exe" "api user --jq .login" 20
  $who = if ($rq.code -eq 0 -and $rq.out -match "^[A-Za-z0-9-]+$") { $rq.out } else { "" }
  Res "GitHub account connected" ([bool]$who) $(if ($who) {$who + " (must be the partner's personal account, never a shared one)"} else {"unreadable"})
  if ($P.github_org -and $who) {
    # The deploy keys of the system repository need the partner to be OWNER of the organisation.
    # user/memberships/orgs/<org> works with the read:org scope gh gets by default;
    # orgs/<org>/memberships/<login> needs admin:org (it gave a wrong RED on the first PC).
    # A 404 here = not a member at all.
    $rr = Bounded "gh.exe" ("api user/memberships/orgs/{0} --jq .role" -f $P.github_org) 20
    $role = if ($rr.code -eq 0) { $rr.out } elseif ($rr.out -match "404") { "not a member" } else { "unreadable" }
    # Only needed for the deploy keys of the system repository, not for the exchange channel: a warning.
    if ($role -eq "admin") { Res ("role in the organisation " + $P.github_org) $true "owner" }
    else { Warn ("role in the organisation " + $P.github_org) ("role '" + $role + "': the current owner invites them as Owner (github.com/orgs/" + $P.github_org + "/people), then they accept; only needed for the deploy keys of " + $P.system_repo) }
  }
}
if ($gh -and -not (Test-Path (Join-Path $exch ".git")) -and -not $Check) {
  gh repo clone $P.exchange_repo $exch -- -q 2>&1 | Out-Null
  Note "clone $($P.exchange_repo) code $LASTEXITCODE"
}
Res "exchange repository cloned" (Test-Path (Join-Path $exch ".git")) $exch
# Git identity of the repository (the first sending failed: "unable to auto-detect email").
# The GitHub noreply address of the connected account: no personal address in the history.
if ($gh -and $who -and (Test-Path (Join-Path $exch ".git")) -and -not $Check) {
  $gid = (Bounded "gh.exe" "api user --jq .id" 20).out
  if ($gid -match "^\d+$") {
    git -C $exch config user.name $who
    git -C $exch config user.email ("{0}+{1}@users.noreply.github.com" -f $gid, $who)
  }
}
# The partner's SYSTEM repository (filled from the server): a local clone to work in the system.
if ($gh -and $P.system_repo) {
  $ds = Join-Path $env:USERPROFILE ($P.system_repo.Split("/")[-1])
  if (-not (Test-Path (Join-Path $ds ".git")) -and -not $Check) {
    $empty = (Bounded "gh.exe" ("api repos/{0}/commits?per_page=1 --jq length" -f $P.system_repo) 20)
    if ($empty.code -eq 0 -and $empty.out -match "^[1-9]") {
      gh repo clone $P.system_repo $ds -- -q 2>&1 | Out-Null
      Note "clone $($P.system_repo) code $LASTEXITCODE"
    }
  }
  if (Test-Path (Join-Path $ds ".git")) { Res "system repository cloned" $true $ds }
  else { Warn "system repository cloned" ("not yet: " + $P.system_repo + " empty or not reachable (it is filled from the server); run the installer again afterwards") }
}
$cd = Get-PSDrive C
$pct = [math]::Round(100 * $cd.Free / ($cd.Used + $cd.Free))
if ($pct -ge 15) { Res "disk C" $true ("{0} % free" -f $pct) }
else { Warn "disk C" ("{0} % free ({1:N1} GB): below 15 %, for the partner to free (this script deletes nothing)" -f $pct, ($cd.Free/1GB)) }
if (Test-Path (Join-Path $exch ".git")) {
  $em = git -C $exch config user.email
  Res "git identity of the repository" ([bool]$em) $(if ($em) {$em} else {"absent: no message can leave"})
}
if (-not (Test-Path $Py) -or -not (Test-Path (Join-Path $dk "install_hook.py"))) {
  $r = "RED python or kit absent: hook cannot be checked"
} elseif (-not $Check) {
  [ordered]@{ repo = $exch; identity = $P.identity; mailboxes = "mailboxes" } | ConvertTo-Json | Set-Content -Path (Join-Path $dk "inbox_hook.json") -Encoding ascii
  $r = & $Py -I -B (Join-Path $dk "install_hook.py") $Py (Join-Path $dk "inbox_hook.py") 2>&1 | Out-String
} else {
  $r = & $Py -I -B (Join-Path $dk "install_hook.py") $Py (Join-Path $dk "inbox_hook.py") --check 2>&1 | Out-String
}
Res "inbox hook (mailbox $($P.identity))" ($r -match "^GREEN") $r.Trim()
if ((Test-Path (Join-Path $exch ".git")) -and (Test-Path (Join-Path $dk "inbox_hook.py"))) {
  $env:INBOX_READ_ONLY = "1"     # read without marking seen: the announcement stays for the partner's Claude session
  $reading = & $Py -I -B (Join-Path $dk "inbox_hook.py") 2>&1 | Out-String
  Remove-Item Env:\INBOX_READ_ONLY
  Res "inbox hook reads the mailbox" ($reading -notmatch "failure|not found|unreadable") $(if ($reading.Trim()) {$reading.Trim()} else {"no new message, read without error"})
}

# 6. Summary -------------------------------------------------------------------------------
$reds = @($Results | Where-Object State -eq "RED")
Write-Host ""
$Results | Format-Table -AutoSize -Wrap | Out-String -Width 200 | Write-Host
$warns = @($Results | Where-Object State -eq "WARN")
$verdict = if ($reds.Count -eq 0) { "GREEN: PC ready" + $(if ($warns.Count) { " ({0} warning(s): {1})" -f $warns.Count, (($warns | ForEach-Object Step) -join " ; ") } else { "" }) } else { "RED: {0} point(s) to take up again: {1}" -f $reds.Count, (($reds | ForEach-Object Step) -join " ; ") }
Note ("=== end: " + $verdict)
Write-Host $verdict -ForegroundColor $(if ($reds.Count) {"Red"} else {"Green"})
# Do NOT open claude by default. The partner already has a Claude session (desktop app, signed in);
# opening the CLI asked for a sign-in again and was taken, rightly, for a new account.
# Only on request: -OpenClaude.
if ($OpenClaude -and $reds.Count -eq 0 -and -not $Check -and -not $NoSignIn -and (Test-Path $claude)) {
  Write-Host "CLAUDE SIGN-IN: the Claude session opens; follow the sign-in in the browser." -ForegroundColor Yellow
  Set-Location $exch
  & $claude ("Check your inbox in this exchange repository (mailboxes/{0}/inbox/) and follow the README." -f $P.identity)
}
exit $(if ($reds.Count) { 1 } else { 0 })
