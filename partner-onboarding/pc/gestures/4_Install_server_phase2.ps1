# 4_Install_server_phase2: runs phase 2 on the partner's server (the vps/ folder and partner.json
# were copied to ~/onboarding/ on the server beforehand). The partner types the password of their
# server account ONCE (sudo). One [RED] line is normal the first time: the missing OpenRouter key;
# a second one if step 2 (the server's deploy key on the system repository) is not done yet.
$j = Join-Path $env:USERPROFILE "partner-setup-log.txt"
$P = Get-Content (Join-Path $PSScriptRoot "partner.json") -Raw | ConvertFrom-Json
Write-Host "Step 4 of 4 - Installing your server. Type the password of your server account ONCE when asked." -ForegroundColor Yellow
Write-Host "One [RED] line is normal the first time (the missing OpenRouter key); two if step 2 is not done yet."
ssh -t $P.vps.alias "sudo bash ~/onboarding/install_phase2.sh --params ~/onboarding/partner.json"
$code = $LASTEXITCODE
$ok = ($code -eq 0)
Add-Content $j -Encoding UTF8 -Value ("{0}  [gesture 4] server phase 2: code {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $code)
Write-Host ""
if ($ok) { Write-Host "GREEN: server installed." -ForegroundColor Green }
else { Write-Host "RED: read the [RED] lines above (one or two are expected, see the top) and send a screenshot to the team that set this up." -ForegroundColor Red }
Read-Host "Press Enter to close"
