<#
.SYNOPSIS
    Build FUTA Voice Studio Windows installer.

.DESCRIPTION
    Run this on a Windows 10/11 x64 machine (or VM). Requires:
      - Python 3.10–3.12 installed (https://www.python.org/downloads/)
      - Internet (downloads PyTorch CPU wheel + deps; cached in venv)
      - Optional: Inno Setup 6 (https://jrsoftware.org/isdl.php) to build .exe installer

.PARAMETER SkipDeps
    Skip pip install (assume venv already provisioned).

.EXAMPLE
    # Đầy đủ build từ scratch (clone repo về rồi):
    powershell -ExecutionPolicy Bypass -File futa_desktop\build-windows.ps1

.NOTES
    Output:
      dist\FUTA Voice Studio\FUTA Voice Studio.exe        (portable folder)
      dist\FUTA-Voice-Studio-Setup-0.1.0.exe              (Inno installer, nếu có)
#>
[CmdletBinding()]
param(
    [switch]$SkipDeps,
    [switch]$SkipInno
)

$ErrorActionPreference = "Stop"
$REPO = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $REPO

Write-Host ""
Write-Host "================================================" -ForegroundColor Green
Write-Host " FUTA Voice Studio — Windows build" -ForegroundColor Green
Write-Host "================================================" -ForegroundColor Green
Write-Host "Repo:    $REPO"

# ---------- 1. Locate Python ----------
$pythonExe = $null
foreach ($candidate in @("py -3.12", "py -3.11", "py -3.10", "python")) {
    try {
        $version = & $candidate.Split(" ")[0] $candidate.Split(" ")[1..($candidate.Split(" ").Count-1)] --version 2>&1
        if ($version -match "Python 3\.(10|11|12)") {
            $pythonExe = $candidate
            Write-Host "Python:  $pythonExe ($version)" -ForegroundColor Cyan
            break
        }
    } catch {}
}
if (-not $pythonExe) {
    throw "Không tìm thấy Python 3.10–3.12. Cài từ https://www.python.org/downloads/ rồi tick 'Add Python to PATH'."
}

# ---------- 2. Setup venv ----------
$venvPath = Join-Path $REPO ".venv-win"
$venvPython = Join-Path $venvPath "Scripts\python.exe"

if (-not (Test-Path $venvPython)) {
    Write-Host "`n[1/5] Tạo venv Windows tại $venvPath …" -ForegroundColor Yellow
    Invoke-Expression "$pythonExe -m venv `"$venvPath`""
}

# ---------- 3. Install deps ----------
if (-not $SkipDeps) {
    Write-Host "`n[2/5] Nâng cấp pip + cài deps (lần đầu ~5–10 phút) …" -ForegroundColor Yellow
    & $venvPython -m pip install --upgrade pip wheel setuptools

    # PyTorch CPU wheel cho Windows (không cần CUDA cho TTS — chậm hơn nhưng chạy được)
    & $venvPython -m pip install torch==2.8.0 torchaudio==2.8.0 `
        --index-url https://download.pytorch.org/whl/cpu

    # OmniVoice + UI deps (omnivoice từ PyPI nếu có, hoặc -e ./omnivoice)
    & $venvPython -m pip install -e . --no-deps --quiet
    & $venvPython -m pip install `
        "transformers>=5.3.0" accelerate pydub gradio tensorboardX webdataset `
        numpy soundfile librosa fastapi "uvicorn[standard]" `
        "pywebview>=5.0" pythonnet imageio-ffmpeg `
        "pyinstaller>=6.5"
}

# ---------- 4. Run PyInstaller ----------
Write-Host "`n[3/5] Build .exe bằng PyInstaller (10–15 phút) …" -ForegroundColor Yellow
if (Test-Path "build") { Remove-Item -Recurse -Force build }
if (Test-Path "dist")  { Remove-Item -Recurse -Force dist  }

$pyinstaller = Join-Path $venvPath "Scripts\pyinstaller.exe"
& $pyinstaller --noconfirm --clean "futa_desktop\futa_voice_studio.spec"

$exeFolder = Join-Path $REPO "dist\FUTA Voice Studio"
$exePath = Join-Path $exeFolder "FUTA Voice Studio.exe"
if (-not (Test-Path $exePath)) {
    throw "PyInstaller xong nhưng không thấy $exePath"
}
Write-Host "[3/5] OK — portable folder: $exeFolder" -ForegroundColor Green

# ---------- 5. Build Inno Setup installer ----------
if (-not $SkipInno) {
    Write-Host "`n[4/5] Tìm Inno Setup compiler (ISCC.exe) …" -ForegroundColor Yellow
    $iscc = $null
    foreach ($p in @(
        "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
        "${env:ProgramFiles}\Inno Setup 6\ISCC.exe",
        "C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
    )) {
        if (Test-Path $p) { $iscc = $p; break }
    }
    if ($iscc) {
        Write-Host "      ISCC: $iscc" -ForegroundColor Cyan
        & $iscc "futa_desktop\inno-setup.iss"
        Write-Host "[4/5] OK — installer ở dist\FUTA-Voice-Studio-Setup-0.1.0.exe" -ForegroundColor Green
    } else {
        Write-Host "      Bỏ qua bước Inno Setup — cài tại https://jrsoftware.org/isdl.php rồi chạy lại." -ForegroundColor DarkYellow
    }
}

Write-Host "`n[5/5] HOÀN TẤT ✅" -ForegroundColor Green
Write-Host ""
Write-Host "Test thử:"
Write-Host "  & `"$exePath`""
Write-Host ""
Write-Host "Files trong dist\:"
Get-ChildItem dist | Format-Table Name, @{Name="Size";Expression={
    if ($_.PSIsContainer) { "(folder)" }
    else { "{0:N1} MB" -f ($_.Length / 1MB) }
}}, LastWriteTime
