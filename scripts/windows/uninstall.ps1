# Stops OpenRGB Game of Life and removes the login shortcut. The folder itself is left in place.
& (Join-Path $PSScriptRoot "stop.ps1")
$lnk = Join-Path ([Environment]::GetFolderPath("Startup")) "OpenRGB Game of Life.lnk"
if (Test-Path $lnk) { Remove-Item $lnk -Force; Write-Host "Autostart removed." }
Write-Host "Uninstalled. Delete this folder to remove everything."
