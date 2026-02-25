Param(
  [switch]$NonInteractive,
  [switch]$FromPyPI,
  [ValidateSet('pipx','pip_user','pip_editable')] [string]$Method = 'pipx',
  [switch]$NoPath,
  [switch]$Prereqs,
  [switch]$UninstallOnly
)

$Here = Split-Path -Parent $MyInvocation.MyCommand.Path

$py = "py"
if (-not (Get-Command $py -ErrorAction SilentlyContinue)) {
  $py = "python"
}

$args = @()
if ($NonInteractive) { $args += "--non-interactive" }
if ($FromPyPI) { $args += "--from-pypi" }
if ($NoPath) { $args += "--no-path" }
if ($Prereqs) { $args += "--prereqs" }
if ($UninstallOnly) { $args += "--uninstall-only" }
$args += @("--method", $Method)

& $py -3 "$Here\install_blockbus.py" @args
