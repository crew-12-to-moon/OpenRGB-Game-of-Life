# Stops OpenRGB Game of Life (only this program; OpenRGB itself keeps running).
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$life = Join-Path $Root "life.py"
Get-CimInstance Win32_Process -Filter "Name='pythonw.exe' OR Name='python.exe'" |
    Where-Object { $_.CommandLine -and $_.CommandLine.Contains($life) } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
