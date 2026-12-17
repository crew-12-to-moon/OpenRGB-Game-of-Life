# Starts OpenRGB Game of Life in the background (stops a running copy first).
$Root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
& (Join-Path $PSScriptRoot "stop.ps1")
Start-Process -FilePath (Join-Path $Root ".venv\Scripts\pythonw.exe") `
    -ArgumentList "`"$(Join-Path $Root 'life.py')`"" -WorkingDirectory "$Root" -WindowStyle Hidden
Write-Host "Started. It waits for OpenRGB and the keyboard (wired mode) if they are not ready yet."
