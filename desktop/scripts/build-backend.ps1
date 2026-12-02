$ErrorActionPreference = "Stop"

$DesktopRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$DesktopRoot = Split-Path -Parent $DesktopRoot
$RepoRoot = Split-Path -Parent $DesktopRoot

Push-Location $RepoRoot
try {
    python -m PyInstaller --version | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller is missing. Run: python -m pip install -r desktop/requirements-build.txt"
    }

    $Dist = Join-Path $DesktopRoot "build\backend"
    $Work = Join-Path $DesktopRoot "build\pyinstaller"
    $Spec = Join-Path $DesktopRoot "build\spec"
    $ConfigRoot = Join-Path $RepoRoot "config"
    New-Item -ItemType Directory -Force -Path $Dist, $Work, $Spec | Out-Null

    $Arguments = @(
        "-m", "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--name", "study-agent-backend",
        "--distpath", $Dist,
        "--workpath", $Work,
        "--specpath", $Spec,
        "--paths", $RepoRoot,
        "--paths", (Join-Path $RepoRoot "src"),
        "--collect-all", "playwright",
        "--collect-all", "certifi",
        "--add-data", ((Join-Path $ConfigRoot "model_profiles.json") + ";config"),
        "--add-data", ((Join-Path $ConfigRoot "observability.json") + ";config"),
        "--add-data", ((Join-Path $ConfigRoot "browser_automation.json") + ";config"),
        "--add-data", ((Join-Path $ConfigRoot "prompts.json") + ";config"),
        "--hidden-import", "playwright.sync_api",
        "--hidden-import", "playwright.async_api",
        "desktop\backend_entry.py"
    )

    & python @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller failed with exit code $LASTEXITCODE"
    }

    $Executable = Join-Path $Dist "study-agent-backend\study-agent-backend.exe"
    if (-not (Test-Path $Executable)) {
        throw "Backend executable was not produced: $Executable"
    }

    Write-Host ""
    Write-Host "Python sidecar built successfully:"
    Write-Host $Executable
}
finally {
    Pop-Location
}
