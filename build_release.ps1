# CleverCalculator v0.1.0 release builder
# 用法: powershell -ExecutionPolicy Bypass -File .\build_release.ps1
param(
    [switch]$SkipTests
)

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$version = "0.1.0"
$python = (Get-Command python -ErrorAction Stop).Source
$distDir = Join-Path $root "dist\CleverCalculator"
$releaseDir = Join-Path $root "release"

function Write-Step([string]$text) {
    Write-Host ""
    Write-Host "==> $text" -ForegroundColor Cyan
}

function Invoke-Checked([string]$label, [scriptblock]$action) {
    & $action
    if ($LASTEXITCODE -ne 0) {
        throw "$label failed (exit code $LASTEXITCODE)"
    }
}

if (-not $SkipTests) {
    Write-Step "Running engine tests"
    $env:PYTHONIOENCODING = "utf-8"
    Invoke-Checked "engine tests" { & $python -m clevercalc.tests.test_engines }
    Write-Step "Running updater tests"
    Invoke-Checked "updater tests" { & $python -m clevercalc.tests.test_updater }
    Write-Step "Running GUI smoke tests"
    Invoke-Checked "GUI tests" { & $python -m clevercalc.tests.test_gui_smoke }
}

Write-Step "Cleaning build/dist/release"
foreach ($path in @((Join-Path $root "build"), (Join-Path $root "dist"), $releaseDir)) {
    if (Test-Path -LiteralPath $path) {
        Remove-Item -LiteralPath $path -Recurse -Force
    }
}
New-Item -ItemType Directory -Force -Path $releaseDir | Out-Null

Write-Step "Building one-dir executable with PyInstaller"
Invoke-Checked "PyInstaller" {
    & $python -m PyInstaller "$root\CleverCalculator.spec" --noconfirm --clean
}

$exe = Join-Path $distDir "CleverCalculator.exe"
if (-not (Test-Path -LiteralPath $exe)) {
    throw "PyInstaller did not produce $exe"
}

Write-Step "Writing portable readme"
$portableReadme = @"
CleverCalculator v$version
====================

双击 CleverCalculator.exe 运行。

历史记录默认保存在本目录的 data\hiscal.json;如果本目录不可写,
会自动改用 %LOCALAPPDATA%\CleverCalculator\hiscal.json。
也可以用环境变量 CLEVERCALC_DATA_DIR 指定数据目录。

自动检查更新:
    启动时通过 jsDelivr 镜像检查 GitHub 上的 version.json,
    也可以在“帮助 → 检查更新”中手动检查。
    GitHub: https://github.com/Shikaraw/CleverCalculator

命令行自检:
    CleverCalculator.exe --self-test
"@
[System.IO.File]::WriteAllText(
    (Join-Path $distDir "README.txt"),
    $portableReadme,
    [System.Text.UTF8Encoding]::new($false)
)

Write-Step "Self-testing packaged executable"
$env:QT_QPA_PLATFORM = "offscreen"
$env:QT_QPA_FONTDIR = "C:\Windows\Fonts"
$smokeData = Join-Path $env:TEMP ("cc-smoke-" + [guid]::NewGuid().ToString("N"))
$env:CLEVERCALC_DATA_DIR = $smokeData
# PowerShell 5.1 的 Start-Process 对环境变量大小写敏感,先去掉重复的 no_proxy
Remove-Item Env:no_proxy -ErrorAction SilentlyContinue
$proc = Start-Process -FilePath $exe -ArgumentList "--self-test" -PassThru
if (-not $proc.WaitForExit(60000)) {
    $proc.Kill()
    throw "packaged executable self-test timed out"
}
if ($proc.ExitCode -ne 0) {
    throw "packaged executable self-test failed (exit code $($proc.ExitCode)); see %TEMP%\CleverCalculator-selftest.log"
}
Remove-Item -LiteralPath $smokeData -Recurse -Force -ErrorAction SilentlyContinue
Write-Host "packaged executable engines, mathtex, ODE and plotting all pass"

Write-Step "Creating portable zip"
$zip = Join-Path $releaseDir "CleverCalculator-v$version-portable.zip"
Compress-Archive -Path (Join-Path $distDir "*") -DestinationPath $zip -Force

Write-Step "Building installer with Inno Setup"
$iscc = (Get-Command iscc -ErrorAction SilentlyContinue).Source
if (-not $iscc) {
    $candidates = @(
        (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe"),
        "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
        "C:\Program Files\Inno Setup 6\ISCC.exe"
    )
    foreach ($candidate in $candidates) {
        if (Test-Path -LiteralPath $candidate) { $iscc = $candidate; break }
    }
}
if (-not $iscc) {
    throw "ISCC.exe not found. Install Inno Setup 6 first."
}
Invoke-Checked "Inno Setup" { & $iscc "$root\installer\CleverCalculator.iss" }

$setup = Join-Path $releaseDir "CleverCalculator-Setup-v$version.exe"
if (-not (Test-Path -LiteralPath $setup)) {
    throw "Inno Setup did not produce $setup"
}

Write-Step "Artifacts"
Get-ChildItem -LiteralPath $releaseDir | Select-Object Name, @{N="Size MB"; E={[math]::Round($_.Length / 1MB, 1)}} | Format-Table -AutoSize
Write-Host "Portable exe: $exe" -ForegroundColor Green
Write-Host "Portable zip: $zip" -ForegroundColor Green
Write-Host "Installer:    $setup" -ForegroundColor Green
