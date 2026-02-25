<# 
BlockBus local installer (Windows PowerShell)

- Installs BlockBus for the current user (no admin) from:
  - the current directory (default), OR
  - a git repo URL (optional)

- Optionally adds the user Scripts directory to PATH (User scope).

Usage:
  powershell -ExecutionPolicy Bypass -File .\scripts\install_windows.ps1
  powershell -ExecutionPolicy Bypass -File .\scripts\install_windows.ps1 -SourcePath .
  powershell -ExecutionPolicy Bypass -File .\scripts\install_windows.ps1 -RepoUrl <GIT_URL> -CloneDir "$env:LOCALAPPDATA\blockbus-src"
  powershell -ExecutionPolicy Bypass -File .\scripts\install_windows.ps1 -NoPath

After install:
  blockbus --help
  blockbus init MyProject --venv --git

#>

param(
  [string]$SourcePath = ".",
  [string]$RepoUrl = "",
  [string]$CloneDir = "",
  [switch]$NoPath
)

$ErrorActionPreference = "Stop"

function Get-UserBase {
  $py = Get-Command py -ErrorAction SilentlyContinue
  if (-not $py) { throw "Python launcher 'py' not found. Install Python 3.10+ from python.org and retry." }
  $userBase = & py -3 -c "import site; print(site.getuserbase())"
  return $userBase.Trim()
}

function Ensure-UserScriptsOnPath {
  param([string]$ScriptsDir)

  if ($NoPath) {
    Write-Host "[install] Skipping PATH edits (-NoPath)"
    return
  }

  $currentUserPath = [Environment]::GetEnvironmentVariable("Path", "User")
  if ($currentUserPath -and $currentUserPath.Split(';') -contains $ScriptsDir) {
    Write-Host "[install] User PATH already contains: $ScriptsDir"
    return
  }

  $newPath = if ($currentUserPath) { "$currentUserPath;$ScriptsDir" } else { "$ScriptsDir" }
  [Environment]::SetEnvironmentVariable("Path", $newPath, "User")
  Write-Host "[install] Added to User PATH: $ScriptsDir"
  Write-Host "[install] Restart your terminal to pick up PATH changes."
}

# Clone if requested
$src = Resolve-Path $SourcePath
if ($RepoUrl -ne "") {
  if ($CloneDir -eq "") { $CloneDir = Join-Path $env:LOCALAPPDATA "blockbus-src" }
  if (Test-Path (Join-Path $CloneDir ".git")) {
    Write-Host "[install] Updating existing clone: $CloneDir"
    git -C $CloneDir pull --ff-only | Out-Null
  } else {
    Write-Host "[install] Cloning: $RepoUrl -> $CloneDir"
    git clone $RepoUrl $CloneDir | Out-Null
  }
  $src = Resolve-Path $CloneDir
}

Write-Host "[install] Source: $src"
Write-Host "[install] Delegating to scripts/installer/install_blockbus.py (cross-platform)"

$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$installer = Join-Path $here "installer\install_blockbus.py"

$args = @("--source", $src, "--method", "pip_user")
if ($NoPath) { $args += "--no-path" }

& py -3 $installer @args
