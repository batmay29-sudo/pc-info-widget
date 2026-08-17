# Build PC Info Widget installer for Windows.
# Output: dist\PCInfoWidget.exe and (if Inno Setup is installed) dist\PCInfoWidget-Setup.exe

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "Installing build dependencies..."
python -m pip install -r requirements.txt -q
python -m pip install pyinstaller -q

Write-Host "Building executable..."
if (Test-Path "build") { Remove-Item -Recurse -Force "build" }
if (Test-Path "dist\PCInfoWidget.exe") { Remove-Item -Force "dist\PCInfoWidget.exe" }

python -m PyInstaller --noconfirm pc-info-widget.spec

if (-not (Test-Path "dist\PCInfoWidget.exe")) {
    throw "Build failed: dist\PCInfoWidget.exe was not created."
}

Write-Host "Built: dist\PCInfoWidget.exe"

$innoPaths = @(
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "${env:ProgramFiles}\Inno Setup 6\ISCC.exe"
)

$iscc = $innoPaths | Where-Object { Test-Path $_ } | Select-Object -First 1

if ($iscc) {
    Write-Host "Building installer with Inno Setup..."
    & $iscc "installer.iss"
    if (Test-Path "Output\PCInfoWidget-Setup.exe") {
        New-Item -ItemType Directory -Force -Path "dist" | Out-Null
        Move-Item -Force "Output\PCInfoWidget-Setup.exe" "dist\PCInfoWidget-Setup.exe"
        Remove-Item -Recurse -Force "Output" -ErrorAction SilentlyContinue
        Write-Host "Built: dist\PCInfoWidget-Setup.exe"
    }
} else {
    Write-Host ""
    Write-Host "Inno Setup not found. Portable exe is ready at dist\PCInfoWidget.exe"
    Write-Host "Install Inno Setup 6 to also build dist\PCInfoWidget-Setup.exe:"
    Write-Host "https://jrsoftware.org/isinfo.php"
}

Write-Host ""
Write-Host "Done."
