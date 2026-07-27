$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 'Python 3.11+ requerido')"
python -m pytest -q
python scripts\smoke_pipeline.py
python -m pip install --upgrade pyinstaller
python -m PyInstaller --noconfirm --clean solutec_image_manager.spec

$Candidates = @(
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
)
$Iscc = $Candidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $Iscc) {
    throw "Inno Setup 6 no está instalado. Instalalo y volvé a ejecutar este script."
}

& $Iscc "installer\SolutecImageManager.iss"
Write-Host ""
Write-Host "Instalador creado en release\SolutecImageManager-Setup-1.1.7.exe"
