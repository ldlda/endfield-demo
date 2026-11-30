#Requires -Version 7.4
# Build from the locked environment and keep Chromium with its Playwright driver.
$ErrorActionPreference = "Stop"
$PSNativeCommandUseErrorActionPreference = $true
if (-not $IsWindows) { throw "Build this bundle on Windows with PowerShell 7.4 or newer." }

$previousBrowserPath = $env:PLAYWRIGHT_BROWSERS_PATH
$previousEnvironment = $env:UV_PROJECT_ENVIRONMENT
Push-Location (Join-Path $PSScriptRoot "..\..")
try {
    $env:UV_PROJECT_ENVIRONMENT = Join-Path (Get-Location) "build\windows-env"
    $env:PLAYWRIGHT_BROWSERS_PATH = "0"
    uv sync --locked --group packaging
    uv run --no-sync python -m playwright install chromium --no-shell
    uv run --no-sync pyinstaller --noconfirm packaging/windows/endfield-helper.spec
    Copy-Item -LiteralPath LICENSE, LICENSE-MIT, LICENSE-APACHE, endfield_helper/config/config.example.toml -Destination "dist/Endfield Helper"
    tar.exe -a -cf "dist/endfield-helper-windows.zip" -C dist "Endfield Helper"
}
finally {
    $env:PLAYWRIGHT_BROWSERS_PATH = $previousBrowserPath
    $env:UV_PROJECT_ENVIRONMENT = $previousEnvironment
    Pop-Location
}
