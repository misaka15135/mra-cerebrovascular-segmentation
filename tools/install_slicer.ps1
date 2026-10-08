param([switch]$DownloadOnly, [string]$Aria2Path = '', [string]$InstallDir = '')
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$softwareDir = Join-Path $projectRoot 'software'
New-Item -ItemType Directory -Path $softwareDir -Force | Out-Null
$installer = Join-Path $softwareDir 'Slicer-5.12.4-win-amd64.exe'
# File ID/name/size/hash verified through the official Kitware item/files API.
$sourceUrl = 'https://slicer-packages.kitware.com/api/v1/file/6aa1db0bce9de556d30112c6/download'
$expectedSha = '5ba320cb67f0acdaacf0a31380e9cf3b9f46d05f57a53da7e04ebcd9490251ecbe998bfefdbdab1f747e038653177868cdb0ad30986473b9d68efba0f4c6045c'
$needsDownload = -not (Test-Path -LiteralPath $installer)
if (-not $needsDownload) {
    $needsDownload = (Get-FileHash -LiteralPath $installer -Algorithm SHA512).Hash.ToLowerInvariant() -ne $expectedSha
}
if ($needsDownload) {
    if ($Aria2Path -and (Test-Path -LiteralPath $Aria2Path)) {
        & $Aria2Path --continue=true --allow-overwrite=true --auto-file-renaming=false --file-allocation=none --split=8 --max-connection-per-server=8 --min-split-size=8M --max-tries=3 --retry-wait=3 --summary-interval=30 --console-log-level=warn --download-result=hide --dir=$softwareDir --out=Slicer-5.12.4-win-amd64.exe $sourceUrl
    } else {
        & curl.exe --fail --location --continue-at - --retry 2 --retry-all-errors --max-time 900 --output $installer $sourceUrl
    }
    if ($LASTEXITCODE -ne 0) { throw "Download incomplete ($LASTEXITCODE); keep partial file for later resume." }
}
$actualSha = (Get-FileHash -LiteralPath $installer -Algorithm SHA512).Hash.ToLowerInvariant()
if ($actualSha -ne $expectedSha) { throw 'Slicer SHA512 mismatch; installation stopped.' }
Write-Output "Verified Slicer installer SHA512: $actualSha"
if (-not $DownloadOnly) {
    if (-not $InstallDir) { $InstallDir = Join-Path $env:LOCALAPPDATA 'Programs\MRA-Slicer-5.12.4' }
    # Slicer officially requires an ASCII installation path on Windows.
    if ($InstallDir -match '[^\x20-\x7E]') { throw 'Slicer install directory must contain ASCII characters only.' }
    $process = Start-Process -FilePath $installer -ArgumentList @('/S', "/D=$InstallDir") -WindowStyle Hidden -Wait -PassThru
    if ($process.ExitCode -ne 0) { throw "Slicer installer exit code: $($process.ExitCode)" }
    $slicerExe = Join-Path $InstallDir 'Slicer.exe'
    if (-not (Test-Path -LiteralPath $slicerExe)) { throw 'Installer ended without expected Slicer.exe.' }
    Write-Output "Installed Slicer: $slicerExe"
}
