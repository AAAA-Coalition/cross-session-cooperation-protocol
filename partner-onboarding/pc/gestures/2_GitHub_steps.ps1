# 2_GitHub_steps: the GitHub gestures that change the security of the partner's organisation.
# Run by the partner themselves, with a Yes/No question before EACH change.
# Parameters: partner.json beside it (github_org, system_repo, deploy_key_pub, deploy_key_fingerprint).
$j = Join-Path $env:USERPROFILE "partner-setup-log.txt"
function Note([string]$t) { Add-Content $j -Encoding UTF8 -Value ("{0}  [gesture 2] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $t) }
function Finish([bool]$ok, [string]$msg) {
  Note ("{0} -- {1}" -f $(if ($ok) {"GREEN"} else {"RED"}), $msg)
  Write-Host ""; Write-Host $(if ($ok) {"GREEN: $msg"} else {"RED: $msg"}) -ForegroundColor $(if ($ok) {"Green"} else {"Red"})
  Read-Host "Press Enter to close"; exit $(if ($ok) {0} else {1})
}
function Yes([string]$q) { (Read-Host ($q + " [Y/N]")) -match "^[Yy]" }
$env:Path = [Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [Environment]::GetEnvironmentVariable("Path","User")
$P = Get-Content (Join-Path $PSScriptRoot "partner.json") -Raw | ConvertFrom-Json
$org = $P.github_org; $repo = $P.system_repo

Write-Host "Step 2 of 4 - GitHub steps for $org. You will be asked before each change." -ForegroundColor Yellow
gh auth status 2>&1 | Out-Null
if ($LASTEXITCODE -ne 0) { Finish $false "GitHub is not connected: run 1_Connect_GitHub first." }
$who = gh api user --jq .login 2>$null

# a. Owner of the organisation?
$role = gh api "user/memberships/orgs/$org" --jq .role 2>$null
if ($role -ne "admin") {
  Finish $false ("$who is not Owner of $org (role: '$role'). In your browser, signed in as the account that created $org, open github.com/orgs/$org/people, invite $who as Owner, accept the invitation, then run this file again.")
}
Write-Host "a. $who is Owner of $org." -ForegroundColor Green

# b. Allow deploy keys in the organisation (OFF by default in new organisations)
$already = gh api "orgs/$org" --jq .deploy_keys_enabled_for_repositories 2>$null
if ($already -ne "true") {
  if (-not (Yes "b. Allow deploy keys in the organisation $org?")) { Finish $false "stopped at step b (deploy keys not allowed)." }
  gh api -X PATCH "orgs/$org" -F deploy_keys_enabled_for_repositories=true 2>&1 | Out-Null
  $already = gh api "orgs/$org" --jq .deploy_keys_enabled_for_repositories 2>$null
  if ($already -ne "true") { Finish $false "step b failed: deploy keys are still not allowed in $org." }
  Note "deploy keys allowed in $org"
}
Write-Host "b. Deploy keys are allowed in $org." -ForegroundColor Green

# c. The server's key on the system repository, with write access, after checking its fingerprint
$key = $P.deploy_key_pub.Trim()
$tmp = [IO.Path]::GetTempFileName(); Set-Content $tmp $key -Encoding ascii
$fp = ((ssh-keygen -lf $tmp) -split " ")[1]; Remove-Item $tmp
$present = gh api "repos/$repo/keys" --jq ".[] | select(.key == `"$(($key -split ' ')[0..1] -join ' ')`") | .id" 2>$null
if (-not $present) {
  Write-Host ""
  Write-Host "c. Key of your server, to add to $repo with write access:" -ForegroundColor Yellow
  Write-Host ("   fingerprint computed here : " + $fp)
  Write-Host ("   fingerprint announced     : " + $P.deploy_key_fingerprint)
  Write-Host "   On your server, 'ssh-keygen -lf' on the key file must show the same fingerprint."
  if ($fp -ne $P.deploy_key_fingerprint) { Finish $false "the two fingerprints differ: the key is NOT added. Tell the team that set this up." }
  if (-not (Yes "   Same fingerprint as on your server? Add the key")) { Finish $false "stopped at step c (key not added)." }
  $r = gh api -X POST "repos/$repo/keys" -f title="VPS" -f key="$key" -F read_only=false 2>&1 | Out-String
  if ($r -match "already in use") {
    Finish $false "GitHub says this key is already used by another repository (often an empty copy under another account). Remove it there (Settings > Deploy keys of that repository, signed in as that account) or delete that empty copy, then run this file again."
  }
  $present = gh api "repos/$repo/keys" --jq ".[] | select(.key == `"$(($key -split ' ')[0..1] -join ' ')`") | .id" 2>$null
  if (-not $present) { Finish $false ("step c failed: " + $r.Trim()) }
  Note "server key added to $repo (id $present, fingerprint $fp)"
}
Finish $true "all GitHub steps are done: $who Owner, deploy keys allowed, server key on $repo. Your system can now be published from your server."
