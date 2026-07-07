# Build the Poser desktop app on Windows.
# Produces dist\Poser\Poser.exe
#
# Prereqs: an activated Python env with the runtime + build deps installed:
#   pip install -r requirements.txt -r requirements-build.txt
# and Node/npm on PATH. The pose model must exist at
# models\pose_landmarker_full.task (run `python -m app` once to download it).
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "==> Building frontend"
Push-Location frontend
npm ci
npm run build
Pop-Location

Write-Host "==> Bundling with PyInstaller"
python -m PyInstaller --noconfirm Poser.spec

Write-Host "==> Done. Output in .\dist"
