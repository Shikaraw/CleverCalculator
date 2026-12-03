# Sync the pure Python core from the desktop app into the Android project.
# Only core is copied (no Qt/Matplotlib UI, no desktop updater).
$ErrorActionPreference = "Stop"
$repo = Split-Path $PSScriptRoot -Parent
$source = Join-Path $repo "clevercalc\core"
$target = Join-Path $PSScriptRoot "app\src\main\python\clevercalc\core"

New-Item -ItemType Directory -Force -Path $target | Out-Null
Get-ChildItem $source -Filter "*.py" |
    Where-Object { $_.Name -ne "updater.py" } |
    Copy-Item -Destination $target -Force

$init = Join-Path $PSScriptRoot "app\src\main\python\clevercalc\__init__.py"
$content = @'
"""CleverCalculator Android shared core."""

from __future__ import annotations

__version__ = "0.1.0"
__app_name__ = "CleverCalculator"
'@
[System.IO.File]::WriteAllText($init, $content, [System.Text.UTF8Encoding]::new($false))
Write-Host "Synced Python core to $target"
