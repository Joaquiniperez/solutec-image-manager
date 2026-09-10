param([string]$Python = "python")

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path

function Invoke-Checked {
    param([string]$Executable, [string[]]$Arguments)
    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "$Executable fallo con codigo $LASTEXITCODE ($($Arguments -join ' '))."
    }
}

Push-Location $Root
$Staging = $null
try {
    $VersionMatch = [regex]::Match((Get-Content "src\__init__.py" -Raw), '__version__\s*=\s*"([^"]+)"')
    $InstallerText = Get-Content "installer\SolutecImageManager.iss" -Raw
    $InstallerVersion = [regex]::Match($InstallerText, '#define MyAppVersion "([^"]+)"')
    if (-not $VersionMatch.Success -or -not $InstallerVersion.Success -or
        $VersionMatch.Groups[1].Value -ne $InstallerVersion.Groups[1].Value) {
        throw "La version de src/__init__.py no coincide con la del instalador."
    }
    $ArtifactName = "SolutecImageManager-Setup-$($VersionMatch.Groups[1].Value).exe"
    if ($InstallerText -notmatch "(?m)^OutputBaseFilename=$([regex]::Escape([IO.Path]::GetFileNameWithoutExtension($ArtifactName)))\s*$") {
        throw "OutputBaseFilename no coincide con la version del programa."
    }

    Invoke-Checked $Python @("-c", "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 'Python 3.11+ requerido')")
    Invoke-Checked $Python @("-m", "pip", "install", "-r", "requirements-build.txt")
    Invoke-Checked $Python @("-m", "pip", "check")
    Invoke-Checked $Python @("-m", "pytest", "-q")
    Invoke-Checked $Python @("scripts\smoke_pipeline.py")
    $BundleStarted = [DateTime]::UtcNow
    Invoke-Checked $Python @("-m", "PyInstaller", "--noconfirm", "--clean", "solutec_image_manager.spec")
    $Bundle = Get-Item "dist\SolutecImageManager\SolutecImageManager.exe" -ErrorAction Stop
    if ($Bundle.Length -eq 0 -or $Bundle.LastWriteTimeUtc -lt $BundleStarted) {
        throw "PyInstaller no genero un ejecutable nuevo y no vacio."
    }

    $Candidates = @(
        "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
        "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
    )
    $Iscc = $Candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if (-not $Iscc) {
        throw "Inno Setup 6 no esta instalado. Instalalo y volve a ejecutar este script."
    }

    $Release = Join-Path $Root "release"
    New-Item -ItemType Directory -Path $Release -Force | Out-Null
    $Staging = Join-Path $Release (".build-" + [Guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Path $Staging | Out-Null
    Invoke-Checked $Iscc @("/O$Staging", "installer\SolutecImageManager.iss")
    $Artifact = Get-Item (Join-Path $Staging $ArtifactName) -ErrorAction Stop
    if ($Artifact.Length -eq 0) { throw "Inno Setup genero un instalador vacio." }
    Move-Item -LiteralPath $Artifact.FullName -Destination (Join-Path $Release $ArtifactName) -Force
    Write-Host "Instalador creado en release\$ArtifactName"
} finally {
    if ($Staging -and (Test-Path -LiteralPath $Staging)) {
        $ResolvedStaging = (Resolve-Path -LiteralPath $Staging).Path
        $ResolvedRelease = (Resolve-Path -LiteralPath (Join-Path $Root "release")).Path
        if ([IO.Path]::GetDirectoryName($ResolvedStaging) -eq $ResolvedRelease -and
            [IO.Path]::GetFileName($ResolvedStaging) -match '^\.build-[a-f0-9]{32}$') {
            Remove-Item -LiteralPath $ResolvedStaging -Recurse -Force
        }
    }
    Pop-Location
}
