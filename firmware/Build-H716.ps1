[CmdletBinding()]
param([Parameter(Mandatory)][string]$Output)
$ErrorActionPreference='Stop'
if (Test-Path -LiteralPath $Output) { throw 'Choose a new, empty output path.' }
$destination = (New-Item -ItemType Directory -Path $Output).FullName
$libs = Join-Path $destination 'libraries/nivea-h716'
New-Item -ItemType Directory -Path $libs | Out-Null
Copy-Item -Path (Join-Path $PSScriptRoot 'repro-libdeps/*') -Destination $libs -Recurse
$pio = Get-Command pio.exe -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty Source
if (!$pio) { $pio = Join-Path $env:USERPROFILE '.platformio/penv/Scripts/pio.exe' }
$previousBuild=$env:PLATFORMIO_BUILD_DIR
$previousDeps=$env:PLATFORMIO_LIBDEPS_DIR
try {
    $env:PLATFORMIO_BUILD_DIR = Join-Path $destination 'build'
    $env:PLATFORMIO_LIBDEPS_DIR = Join-Path $destination 'libraries'
    & $pio run -d (Join-Path $PSScriptRoot 'nivea') -e nivea-h716 -j 8
    if ($LASTEXITCODE) { throw 'H716 build failed.' }
} finally {
    $env:PLATFORMIO_BUILD_DIR=$previousBuild
    $env:PLATFORMIO_LIBDEPS_DIR=$previousDeps
}

