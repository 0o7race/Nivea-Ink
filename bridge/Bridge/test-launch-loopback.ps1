[CmdletBinding()]
param([Parameter(Mandatory)][string]$RuntimeDirectory, [Parameter(Mandatory)][string]$Scratch,
      [string]$TrustedSettings)
$ErrorActionPreference = 'Stop'
if (Test-Path $Scratch) { throw 'Choose a new scratch directory.' }
$null=New-Item -ItemType Directory -Path $Scratch
$dir=(Resolve-Path $Scratch).Path
$runtime=(Resolve-Path $RuntimeDirectory).Path
# An independent launcher namespace and port isolate this test from the daily service.
foreach ($item in 'Start-NiveaBridge.ps1','Start-NiveaBridge.cmd','bridge.py','sources.py','news_source.py','calendar_source.py','github_source.py','weather.py','cities.json.gz','WeatherLocation.ps1','usage_evidence.py','ble_publisher.py','ble_transport','protocol') {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $item) -Destination $dir -Recurse
}
$fixtureRuntime=Join-Path $dir 'runtime'
$null=New-Item -ItemType Directory -Path $fixtureRuntime
$null=New-Item -ItemType Junction -Path (Join-Path $dir '.venv') -Target (Join-Path $runtime '.venv')
$keyFile=Join-Path $fixtureRuntime '.pairing-key.dpapi'
# This key is generated for this test. The production DPAPI file is never read.
$fixtureKey=[guid]::NewGuid().ToString('N')
$secure=ConvertTo-SecureString $fixtureKey -AsPlainText -Force
try { $secure | ConvertFrom-SecureString | Set-Content -LiteralPath $keyFile } finally { $secure.Dispose() }
$config=Join-Path $dir 'settings.json'
$script=Join-Path $dir 'Start-NiveaBridge.ps1'
$proc=$null
$originalLocalAppData=$env:LOCALAPPDATA
try {
    $env:LOCALAPPDATA=$dir
    if ($TrustedSettings) {
        . $script
        $trusted=Get-Content -Raw -LiteralPath $TrustedSettings | ConvertFrom-Json
        if ($trusted.mode -ne 'lan' -or $trusted.assumeMissingZero -isnot [bool] -or $trusted.assumeMissingZero) {
            throw 'Expected saved strict LAN settings for the actual WLAN preflight.'
        }
        $adapters=Get-NetAdapter -Physical
        $address=Select-TrustedAddress $trusted (Get-NetConnectionProfile) $adapters (Get-NetIPAddress -AddressFamily IPv4)
        $trustedAdapter=@($adapters | Where-Object { [string]$_.InterfaceGuid -match [regex]::Escape(([guid]$trusted.interfaceGuid).ToString('D')) })
        if ($trustedAdapter.Count -ne 1) { throw 'Expected one configured physical adapter.' }
        $oldMatch=$trustedAdapter[0].InterfaceGuid -eq [guid]$trusted.interfaceGuid
        Write-Output "Actual WLAN GUID type: $($trustedAdapter[0].InterfaceGuid.GetType().FullName); original comparison: $oldMatch"
        $probe=[Net.Sockets.TcpListener]::new([Net.IPAddress]::Parse($address),0)
        $probe.Start(); $trusted.port=$probe.LocalEndpoint.Port; $probe.Stop()
        $trusted | Add-Member -NotePropertyName lanDiagnostics -NotePropertyValue $true -Force
        $trusted.runtimeDirectory=$fixtureRuntime
        $trusted | ConvertTo-Json | Set-Content -LiteralPath $config
        & $script -Settings $config -CheckOnly
        Write-Output 'PASS: actual saved WLAN and OS bind preflight with a synthetic DPAPI fixture'
    }
    $probe=[Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback,0)
    $probe.ExclusiveAddressUse=$true
    $probe.Start()
    $port=$probe.LocalEndpoint.Port
    @{mode='lan';runtimeDirectory=$fixtureRuntime;port=$port;assumeMissingZero=$false} | ConvertTo-Json | Set-Content -LiteralPath $config
    try {
        $failure=$null
        try { & $script -Settings $config -Loopback -CheckOnly } catch { $failure=$_.Exception.Message }
        if ($failure -notlike 'Port unavailable.*') { throw 'Occupied loopback port was not rejected.' }
        Write-Output 'PASS: OS port conflict'
    } finally { $probe.Stop() }
    & (Join-Path $dir 'Start-NiveaBridge.cmd') -Settings $config -CheckOnly
    if ($LASTEXITCODE) { throw 'CMD loopback preflight failed.' }
    $argsList="-NoProfile -File `"$script`" -Settings `"$config`" -Loopback"
    $proc=Start-Process powershell.exe -ArgumentList $argsList -PassThru -WindowStyle Hidden
    $uri="http://127.0.0.1:$port/api/v1/health"
    $headers=@{Authorization='Bearer '+$fixtureKey}
    $ready=$false
    for ($i=0;$i -lt 40 -and !$proc.HasExited;$i++) {
        try { $health=Invoke-RestMethod -Uri $uri -Headers $headers -TimeoutSec 2; $ready=$health.mode -eq 'live' } catch {}
        if ($ready) {break}; Start-Sleep -Milliseconds 250
    }
    if (!$ready -or $health.version -ne '0.1.10') { throw 'Authenticated loopback health failed.' }
    $snapshot=Invoke-RestMethod -Uri "http://127.0.0.1:$port/api/v1/snapshot" -Headers $headers -TimeoutSec 2
    if ($snapshot.mode -ne 'live' -or !$snapshot.modules) { throw 'Authenticated snapshot failed.' }
    $status=0
    try { Invoke-RestMethod -Uri $uri -TimeoutSec 2 | Out-Null } catch { $status=[int]$_.Exception.Response.StatusCode }
    if ($status -ne 401) { throw 'Missing Bearer was not rejected.' }
    try { & $script -Settings $config; throw 'duplicate accepted' } catch {
        if ($_.Exception.Message -notlike '*already running*') {throw}
    }
    & $script -Stop
    if (!$proc.WaitForExit(20000) -or $proc.ExitCode -ne 0) { throw 'Normal stop failed.' }
    Write-Output 'PASS: synthetic DPAPI, CMD Loopback, health and snapshot authorization, duplicate rejection and orderly stop'
} finally {
    $headers=$null
    $env:LOCALAPPDATA=$originalLocalAppData
    $fixtureKey=$null
    Remove-Item -LiteralPath $keyFile
    if ($proc) {
        if (!$proc.HasExited) {
            try { & $script -Stop; $null=$proc.WaitForExit(20000) } catch {}
        }
        $proc.Dispose()
    }
}

