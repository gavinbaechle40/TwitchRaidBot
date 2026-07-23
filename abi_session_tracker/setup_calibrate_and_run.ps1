param(
    [switch]$ForceCalibration,
    [switch]$SkipCalibration
)

$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

$PythonWingetId = "Python.Python.3.11"
$TesseractWingetId = "UB-Mannheim.TesseractOCR"
$VenvPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
$CalibrationMarker = Join-Path $PSScriptRoot ".calibration_complete"
$ObsMarker = Join-Path $PSScriptRoot ".obs_websocket_complete"

function Write-Step([string]$Message) {
    Write-Host ""
    Write-Host "============================================================" -ForegroundColor DarkGray
    Write-Host $Message -ForegroundColor Cyan
    Write-Host "============================================================" -ForegroundColor DarkGray
}

function Test-Command([string]$Name) {
    return [bool](Get-Command $Name -ErrorAction SilentlyContinue)
}

function Get-Python311 {
    try {
        $version = & py -3.11 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>$null
        if ($LASTEXITCODE -eq 0 -and $version -eq "3.11") { return @("py", "-3.11") }
    } catch {}

    foreach ($candidate in @("python", "python3")) {
        try {
            $version = & $candidate -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>$null
            if ($LASTEXITCODE -eq 0 -and $version -eq "3.11") { return @($candidate) }
        } catch {}
    }
    return $null
}

function Install-WithWinget([string]$Id, [string]$DisplayName) {
    if (-not (Test-Command "winget")) {
        throw "Windows Package Manager (winget) is unavailable. Install or update App Installer from Microsoft Store, then rerun SETUP_AND_RUN.bat."
    }
    Write-Step "Installing $DisplayName"
    & winget install --id $Id --exact --accept-package-agreements --accept-source-agreements --silent
    if ($LASTEXITCODE -ne 0) { throw "$DisplayName installation failed with exit code $LASTEXITCODE." }
}

Write-Host ""
Write-Host "ABI SESSION TRACKER 2.0 - ONE-CLICK SETUP" -ForegroundColor Green
Write-Host "The first run may take several minutes." -ForegroundColor Gray

$PythonCommand = Get-Python311
if (-not $PythonCommand) {
    Install-WithWinget $PythonWingetId "Python 3.11"
    $env:Path = "$([Environment]::GetEnvironmentVariable('Path','Machine'));$([Environment]::GetEnvironmentVariable('Path','User'))"
    $PythonCommand = Get-Python311
    if (-not $PythonCommand) { throw "Python 3.11 was installed but is not yet visible. Restart Windows and run SETUP_AND_RUN.bat again." }
} else {
    Write-Host "Python 3.11 found." -ForegroundColor Green
}

$tesseractPaths = @(
    "$env:ProgramFiles\Tesseract-OCR\tesseract.exe",
    "${env:ProgramFiles(x86)}\Tesseract-OCR\tesseract.exe",
    "$env:LOCALAPPDATA\Programs\Tesseract-OCR\tesseract.exe"
)
$TesseractExe = $tesseractPaths | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $TesseractExe -and (Test-Command "tesseract")) { $TesseractExe = (Get-Command tesseract).Source }
if (-not $TesseractExe) {
    Install-WithWinget $TesseractWingetId "Tesseract OCR"
    $TesseractExe = $tesseractPaths | Where-Object { Test-Path $_ } | Select-Object -First 1
}
if (-not $TesseractExe) { throw "Tesseract installed but tesseract.exe could not be located." }
$env:TESSERACT_CMD = $TesseractExe
Write-Host "Tesseract found: $TesseractExe" -ForegroundColor Green

if (-not (Test-Path $VenvPython)) {
    Write-Step "Creating isolated Python environment"
    if ($PythonCommand.Count -eq 2) { & $PythonCommand[0] $PythonCommand[1] -m venv ".venv" }
    else { & $PythonCommand[0] -m venv ".venv" }
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $VenvPython)) { throw "Virtual environment creation failed." }
} else {
    Write-Host "Python virtual environment already exists." -ForegroundColor Green
}

Write-Step "Installing tracker dependencies"
& $VenvPython -m pip install --upgrade pip setuptools wheel
if ($LASTEXITCODE -ne 0) { throw "pip upgrade failed." }
if (-not (Test-Path "requirements.txt")) { throw "requirements.txt is missing." }
& $VenvPython -m pip install -r "requirements.txt"
if ($LASTEXITCODE -ne 0) { throw "Python dependency installation failed." }

@{ tesseract_cmd = $TesseractExe } | ConvertTo-Json | Set-Content -LiteralPath ".tesseract_path.json" -Encoding UTF8

if (-not (Test-Path $ObsMarker)) {
    Write-Step "Configuring OBS WebSocket capture"
    Write-Host "Open OBS before continuing." -ForegroundColor Yellow
    Write-Host "In OBS, enable Tools > WebSocket Server Settings." -ForegroundColor Yellow
    Read-Host "Press ENTER when OBS is open and the WebSocket server is enabled"
    & $VenvPython "configure_obs_websocket.py"
    if ($LASTEXITCODE -ne 0) { throw "OBS WebSocket configuration did not finish successfully." }
    New-Item -ItemType File -Path $ObsMarker -Force | Out-Null
} else {
    Write-Host "Existing OBS WebSocket configuration found." -ForegroundColor Green
}

$ShouldCalibrate = $ForceCalibration -or (-not (Test-Path $CalibrationMarker))
if ($SkipCalibration) { $ShouldCalibrate = $false }

if ($ShouldCalibrate) {
    Write-Step "Starting screen calibration"
    Write-Host "Open Arena Breakout: Infinite and OBS before continuing." -ForegroundColor Yellow
    Write-Host "Use the same game resolution and ABI UI scaling you will use while streaming. No projector is required." -ForegroundColor Yellow
    Read-Host "Press ENTER when the game and OBS are ready"
    & $VenvPython "calibrate.py"
    if ($LASTEXITCODE -ne 0) { throw "Calibration did not finish successfully." }
    New-Item -ItemType File -Path $CalibrationMarker -Force | Out-Null
    Write-Host "Calibration saved." -ForegroundColor Green
} else {
    Write-Host "Existing calibration found. Calibration skipped." -ForegroundColor Green
    Write-Host "Use SETUP_AND_RUN.bat --recalibrate whenever calibration needs to be redone." -ForegroundColor Gray
}

Write-Step "Starting ABI Session Tracker"
Write-Host "Keep this window open while the tracker is running." -ForegroundColor Yellow
Write-Host "Control panel: http://127.0.0.1:3030/control" -ForegroundColor Gray
Write-Host "Overlay:       http://127.0.0.1:3030/" -ForegroundColor Gray
Write-Host "Diagnostics:   http://127.0.0.1:3030/diagnostics" -ForegroundColor Gray
& $VenvPython "app.py"
$exitCode = $LASTEXITCODE
Write-Host ""
Write-Host "Tracker stopped with exit code $exitCode." -ForegroundColor Yellow
Read-Host "Press ENTER to close"
exit $exitCode
