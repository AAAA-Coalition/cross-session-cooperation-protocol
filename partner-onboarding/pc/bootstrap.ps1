# bootstrap.ps1 -- the ONE entry point on a partner's PC.
#
# Typed by US during the remote-assistance session (Windows Quick Assist), in an ADMINISTRATOR PowerShell:
#   irm <public address>/bootstrap.ps1 | iex
# or, if the file is not hosted publicly, pasted as it is into the window.
# Nothing here is secret: the kit and partner.json live in the partner's PRIVATE exchange
# repository (folder setup/), read with THEIR GitHub account after they sign in through the browser.
#
# What this script does, and nothing else:
#   1. installs GitHub CLI if missing (winget), PATH re-read at once;
#   2. connects gh to the partner's account (browser: they click Authorize);
#   3. clones their exchange repository (setup/ = installer, scripts, partner.json);
#   4. runs setup\install_pc.ps1 from that clone, which does all the rest and says GREEN / RED.
# The exchange repository is asked once (owner/name), or passed in $env:PARTNER_EXCHANGE_REPO.

$ErrorActionPreference = "Continue"
function Reload { $env:Path = [Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [Environment]::GetEnvironmentVariable("Path","User") }
function Stop-Red([string]$m) { Write-Host "RED: $m" -ForegroundColor Red; return }

$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $admin) { Stop-Red "open PowerShell as administrator, then run this again."; return }

$repo = $env:PARTNER_EXCHANGE_REPO
if (-not $repo) { $repo = Read-Host "Exchange repository (owner/name), for example Owner-Org/example-exchange" }
if ($repo -notmatch "^[A-Za-z0-9-]+/[A-Za-z0-9._-]+$") { Stop-Red "repository name not understood: $repo"; return }

# 1. GitHub CLI
Reload
if (-not (Get-Command gh -ErrorAction SilentlyContinue)) {
  Write-Host "Installing GitHub CLI..." -ForegroundColor Yellow
  winget install --id GitHub.cli -e --silent --accept-package-agreements --accept-source-agreements --disable-interactivity | Out-Null
  Reload
}
if (-not (Get-Command gh -ErrorAction SilentlyContinue)) { Stop-Red "GitHub CLI could not be installed (winget)."; return }

# 2. The partner's GitHub account (judged on the EXIT CODE, never on the text)
gh auth status *> $null
if ($LASTEXITCODE -ne 0) {
  Write-Host "GITHUB: a browser page opens. Sign in with YOUR personal account, then click Authorize." -ForegroundColor Yellow
  gh auth login --hostname github.com --git-protocol https --web
  gh auth status *> $null
  if ($LASTEXITCODE -ne 0) { Stop-Red "GitHub is not connected. Run this again."; return }
}
$who = gh api user --jq .login 2>$null
Write-Host "GitHub connected as $who." -ForegroundColor Green

# 3. Exchange repository (setup/ holds the installer and partner.json)
$dest = Join-Path $env:USERPROFILE ($repo.Split("/")[-1])
if (-not (Test-Path (Join-Path $dest ".git"))) {
  gh repo clone $repo $dest -- -q
  if ($LASTEXITCODE -ne 0) { Stop-Red "cannot clone $repo with account $who (invitation accepted?)."; return }
} else {
  git -C $dest pull -q --ff-only
}
$inst = Join-Path $dest "setup\install_pc.ps1"
$par  = Join-Path $dest "setup\partner.json"
if (-not (Test-Path $inst) -or -not (Test-Path $par)) { Stop-Red "the setup folder is missing in $repo (installer or partner.json)."; return }

# 4. Installer: it does all the rest and shows GREEN / RED for each step
Write-Host "Running the installer..." -ForegroundColor Yellow
powershell -NoProfile -ExecutionPolicy Bypass -File $inst -Params $par
