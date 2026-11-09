# 3_Free_up_space_OneDrive: sets the partner's OneDrive folders to "online only"
# (attrib +U -P). Nothing is deleted: files stay in OneDrive and reopen with a double-click.
$j = Join-Path $env:USERPROFILE "partner-setup-log.txt"
function Free { $c = Get-PSDrive C; "{0:N1} GB free ({1:N0} %)" -f ($c.Free/1GB), (100*$c.Free/($c.Used+$c.Free)) }
$folders = @(Get-ChildItem $env:USERPROFILE -Directory -Force | Where-Object { $_.Name -like "OneDrive*" -and $_.Name -ne "OneDriveCloudTemp" })
Write-Host "Step 3 of 4 - Free up space. Nothing is deleted: files stay in OneDrive." -ForegroundColor Yellow
Write-Host ("Before : " + (Free))
foreach ($d in $folders) {
  Write-Host ("  " + $d.Name + " ... (can take several minutes)")
  attrib +U -P "$($d.FullName)\*" /s /d 2>&1 | Out-Null
}
Start-Sleep 20
$after = Free
Write-Host ("After  : " + $after) -ForegroundColor Green
Write-Host "OneDrive frees the space in the background; the number may keep growing for a while."
Add-Content $j -Encoding UTF8 -Value ("{0}  [gesture 3] OneDrive online only: {1} folder(s); after: {2}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $folders.Count, $after)
Read-Host "Press Enter to close"
