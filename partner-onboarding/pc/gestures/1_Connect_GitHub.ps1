# 1_Connect_GitHub: gives gh the organisation right (admin:org). The partner runs this file
# themselves: it is their gesture and their consent. Their browser opens: click Authorize.
$j = Join-Path $env:USERPROFILE "partner-setup-log.txt"
function Finish([bool]$ok, [string]$msg) {
  Add-Content $j -Encoding UTF8 -Value ("{0}  [gesture 1] {1} -- {2}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $(if ($ok) {"GREEN"} else {"RED"}), $msg)
  Write-Host ""; Write-Host $(if ($ok) {"GREEN: $msg"} else {"RED: $msg"}) -ForegroundColor $(if ($ok) {"Green"} else {"Red"})
  Read-Host "Press Enter to close"; exit $(if ($ok) {0} else {1})
}
$env:Path = [Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [Environment]::GetEnvironmentVariable("Path","User")
Write-Host "Step 1 of 4 - GitHub: a browser page opens. Check it shows YOUR personal account, then click Authorize." -ForegroundColor Yellow
gh auth refresh -h github.com -s admin:org
$s = gh auth status 2>&1 | Out-String
if ($LASTEXITCODE -ne 0) { Finish $false "GitHub is not connected. Run this file again." }
$who = gh api user --jq .login 2>$null
if ($s -notmatch "admin:org") { Finish $false "connected as $who, but the organisation right was not granted. Run this file again and click Authorize." }
Finish $true "GitHub connected as $who with the organisation right. Next: 2_GitHub_steps."
