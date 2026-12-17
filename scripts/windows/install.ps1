<#
.SYNOPSIS
  Installs OpenRGB Game of Life for the current user and starts it at login.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\windows\install.ps1 -Device "Kreo Swarm"

.PARAMETER Device
  Part of the keyboard's name as OpenRGB shows it. Empty = first keyboard found.
.PARAMETER NoAutostart
  Install without adding the login shortcut.
#>
param(
    [string]$Device = "",
    [switch]$NoAutostart
)
$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Set-Location $Root

# 1. Python 3.8+
$py = $null
foreach ($cand in @("py -3", "python")) {
    try {
        $v = & cmd /c "$cand -c ""import sys; print(sys.version_info >= (3, 8))""" 2>$null
        if ($v -eq "True") { $py = $cand; break }
    } catch {}
}
if (-not $py) { throw "Python 3.8 or newer not found. Install it: winget install Python.Python.3.12" }

# 2. OpenRGB
if (-not (Test-Path "C:\Program Files\OpenRGB\OpenRGB.exe")) {
    Write-Host "OpenRGB not found in C:\Program Files\OpenRGB. Install it: winget install OpenRGB.OpenRGB" -ForegroundColor Yellow
}

# 3. Virtual environment + dependencies
if (-not (Test-Path ".venv")) { & cmd /c "$py -m venv .venv" }
& .\.venv\Scripts\python.exe -m pip install --quiet --upgrade pip
& .\.venv\Scripts\python.exe -m pip install --quiet -r requirements.txt

# 4. Config
if (-not (Test-Path "config.json")) {
    $cfg = Get-Content "config.example.json" -Raw | ConvertFrom-Json
    $cfg.device = $Device
    $json = $cfg | ConvertTo-Json -Depth 5
    [IO.File]::WriteAllText((Join-Path $Root "config.json"), $json, (New-Object System.Text.UTF8Encoding $false))  # no BOM
    Write-Host "Created config.json (device: '$Device')"
}

# 5. Autostart: shortcut in the user's Startup folder (no admin needed)
$startup = [Environment]::GetFolderPath("Startup")
$lnk = Join-Path $startup "OpenRGB Game of Life.lnk"
if (-not $NoAutostart) {
    $sh = New-Object -ComObject WScript.Shell
    $s = $sh.CreateShortcut($lnk)
    $s.TargetPath = Join-Path $Root ".venv\Scripts\pythonw.exe"
    $s.Arguments = "`"$(Join-Path $Root 'life.py')`""
    $s.WorkingDirectory = "$Root"
    $s.Description = "OpenRGB Game of Life (waits for the keyboard in wired mode)"
    $s.Save()
    Write-Host "Autostart enabled: $lnk"
}

# 6. Start now
& (Join-Path $PSScriptRoot "start.ps1")
Write-Host "Done. Log: $(Join-Path $Root 'life.log')" -ForegroundColor Green
