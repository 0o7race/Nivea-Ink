[CmdletBinding()]
param([Parameter(Mandatory)][string]$Scratch, [switch]$Direct)
$ErrorActionPreference = 'Stop'
if (Test-Path -LiteralPath $Scratch) { throw 'Use a new scratch directory.' }
$dir = (New-Item -ItemType Directory -Path $Scratch).FullName
$testId = [guid]::NewGuid()
$sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$taskName = "Nivea Ink Bridge - $sid - Test $testId"
$config = Join-Path $dir 'settings.json'
$keyFile = Join-Path $dir '.pairing-key.dpapi'
$log = Join-Path $dir 'logs/background.log'
$manage = Join-Path $dir 'Manage-NiveaBridge.ps1'
$launcher = Join-Path $dir 'Start-NiveaBridge.ps1'
foreach ($item in 'Manage-NiveaBridge.ps1','Start-NiveaBridge.ps1','background.py','sources.py','news_source.py','calendar_source.py','github_source.py','weather.py','cities.json.gz','WeatherLocation.ps1','usage_evidence.py','ble_publisher.py','ble_transport','protocol') {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $item) -Destination $dir -Recurse
}
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'bridge.py') -Destination (Join-Path $dir 'bridge_service.py')
$null = New-Item -ItemType Junction -Path (Join-Path $dir '.venv') -Target (Join-Path $PSScriptRoot '.venv')
# Only the test entry point can inject this exit. The real HTTP service runs with isolated collectors.
@'
import ctypes, os, sys, threading, time
from pathlib import Path
import bridge_service
here = Path(__file__).resolve().parent
if '--help' not in sys.argv:
    (here / 'child.txt').write_text(f'{os.getpid()} {ctypes.windll.kernel32.GetConsoleWindow()}', encoding='ascii')
    print('private-fixture-marker', flush=True)
    def crash():
        while not (here / 'crash.once').exists():
            time.sleep(0.1)
        (here / 'crash.once').unlink()
        os._exit(7)
    threading.Thread(target=crash, daemon=True).start()
    sys.argv.remove('--account')
    sys.argv.extend(['--no-media', '--github-config', str(here / 'absent.json'), '--codex-home', str(here)])
bridge_service.main()
'@ | Set-Content -LiteralPath (Join-Path $dir 'bridge.py') -Encoding ascii
$key = [guid]::NewGuid().ToString('N')
$secure = ConvertTo-SecureString $key -AsPlainText -Force
try { $secure | ConvertFrom-SecureString | Set-Content -LiteralPath $keyFile } finally { $secure.Dispose() }
$probe = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, 0)
$probe.Start(); $port = $probe.LocalEndpoint.Port; $probe.Stop()
$headers = @{ Authorization = 'Bearer ' + $key }
$uri = "http://127.0.0.1:$port/api/v1"
$cfg = @{ runtimeDirectory=$dir; mode='loopback'; port=$port; assumeMissingZero=$false }
function Save-Settings { $cfg | ConvertTo-Json | Set-Content -LiteralPath $config }
function Manage($op) { & $manage $op -TestId $testId -Settings $config }
function Wait-Health([int]$seconds, [int]$previous=0) {
    $timer = [Diagnostics.Stopwatch]::StartNew()
    while ($timer.Elapsed.TotalSeconds -lt $seconds) {
        try {
            $health = Invoke-RestMethod -Uri "$uri/health" -Headers $headers -TimeoutSec 1
            $identity = (Get-Content -Raw -LiteralPath (Join-Path $dir 'child.txt')).Trim().Split(' ')
            if ($health.version -eq '0.1.10' -and [int]$identity[0] -ne $previous) {
                if ($identity[1] -ne '0') { throw 'Background child has a console.' }
                return [int]$identity[0]
            }
        } catch {
            if ($_.Exception.Message -eq 'Background child has a console.') { throw }
        }
        Start-Sleep -Milliseconds 350
    }
    throw 'Timed out waiting for isolated Bridge.'
}
function Wait-Log($text) {
    for ($i=0; $i -lt 100; $i++) {
        if ((Test-Path -LiteralPath $log) -and (Select-String -LiteralPath $log -SimpleMatch $text -Quiet)) { return }
        Start-Sleep -Milliseconds 250
    }
    throw "Missing log category: $text"
}
function Start-Direct {
    Start-Process -FilePath (Join-Path $dir '.venv/Scripts/pythonw.exe') -ArgumentList ('-I -B "' + (Join-Path $dir 'background.py') + '" "' + $config + '"') -WorkingDirectory $dir -WindowStyle Hidden -PassThru
}
function Stop-Direct($process) {
    if (!$process.HasExited) { & $launcher -Stop }
    if (!$process.WaitForExit(20000) -or $process.ExitCode -ne 0) { throw 'Direct graceful stop failed.' }
}
$owner = $null
$registered = $false
try {
    Save-Settings
    $null = New-Item -ItemType Directory -Path (Split-Path -Parent $log)
    [IO.File]::WriteAllText($log, ('x' * 131070))
    if ($Direct) {
        $owner = Start-Direct
    } else {
        Manage Install
        $registered = $true
        Manage Install
        $svc = New-Object -ComObject Schedule.Service; $svc.Connect()
        $root = $svc.GetFolder('\')
        $def = $root.GetTask($taskName).Definition
        if ($def.Triggers.Count -ne 2 -or $def.Triggers.Item(1).Type -ne 9 -or
            $def.Triggers.Item(2).Repetition.Interval -ne 'PT2M' -or
            $def.Principal.LogonType -ne 3 -or $def.Principal.RunLevel -ne 0 -or
            $def.Settings.MultipleInstances -ne 2 -or $def.Settings.RestartCount -ne 10) { throw 'Task definition mismatch.' }
        foreach ($user in @($def.Principal.UserId, $def.Triggers.Item(1).UserId)) {
            if ($user -ne $sid -and ([Security.Principal.NTAccount]::new($user)).Translate([Security.Principal.SecurityIdentifier]).Value -ne $sid) {throw 'Wrong logon identity.'}
        }
        Write-Output 'PASS actual Scheduler registration, current-user logon trigger, interactive limited principal, duplicate installation.'
        Manage Start
    }
    $child = Wait-Health 25
    $snapshot = Invoke-RestMethod -Uri "$uri/snapshot" -Headers $headers -TimeoutSec 2
    if ($snapshot.bridgeVersion -ne '0.1.10' -or !$snapshot.modules) { throw 'Snapshot failed.' }
    $status = 0
    try { Invoke-RestMethod -Uri "$uri/health" -TimeoutSec 2 | Out-Null } catch { $status=[int]$_.Exception.Response.StatusCode }
    if ($status -ne 401) { throw 'Missing Bearer accepted.' }
    Write-Output 'PASS actual windowless child (GetConsoleWindow=0), DPAPI fixture, authenticated health/snapshot and 401.'
    if (!$Direct) {
        Manage Start
        if ($root.GetTask($taskName).GetInstances(0).Count -ne 1 -or (Wait-Health 5) -ne $child) { throw 'Duplicate process.' }
    }
    Set-Content -LiteralPath (Join-Path $dir 'crash.once') -Value 'fixture'
    Wait-Log 'child-exited'
    if ($Direct) {
        if (!$owner.WaitForExit(15000) -or $owner.ExitCode -eq 0) { throw 'Lost launcher failure code.' }
        $owner.Dispose()
        $owner = Start-Direct
    }
    $recovered = Wait-Health 190 $child
    if ($Direct) { Write-Output 'PASS failure exit propagation and manual relaunch.' }
    else { Write-Output 'PASS actual Task Scheduler recovery after injected child exit, new PID and healthy service.' }
    if ($Direct) { Stop-Direct $owner; $owner.Dispose(); $owner=$null } else { Manage Stop }
    $cfg.mode='lan'; $cfg.lanDiagnostics=$true; $cfg.profileName='Nivea isolated fixture'; $cfg.interfaceGuid=[guid]::NewGuid().ToString()
    Save-Settings
    if ($Direct) { $owner=Start-Direct } else { Manage Start }
    Wait-Log 'waiting-wlan'
    if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) { throw 'Listener before trusted WLAN.' }
    if ($Direct) { Stop-Direct $owner; $owner.Dispose(); $owner=$null } else { Manage Stop }
    Write-Output 'PASS unavailable trusted WLAN waits without a listener; waiting launcher stops gracefully.'
    $cfg.mode='loopback'; Save-Settings
    if ($Direct) { $owner=Start-Direct } else { Manage Start }
    $null = Wait-Health 25 $recovered
    if (!$Direct) {
        Manage Restart
        $null = Wait-Health 25
        Manage Status
        Manage Uninstall; $registered=$false
        if ((Manage Status) -ne 'Not installed.') { throw 'Task remained after uninstall.' }
        Write-Output 'PASS restart, status and uninstall.'
    } else { Stop-Direct $owner; $owner.Dispose(); $owner=$null }
    if (!(Test-Path -LiteralPath "$log.1") -or (Get-Item $log).Length -gt 131072) { throw 'Rotation failed.' }
    foreach ($f in @(Get-ChildItem -Path "$log*")) {
        if (Select-String -LiteralPath $f.FullName -Pattern @($key,'private-fixture-marker') -SimpleMatch -Quiet) { throw 'Unsafe log forwarding.' }
    }
    Write-Output 'PASS lifecycle log rotation and secret/output exclusion.'
} finally {
    if ($registered) { Manage Uninstall }
    if ($owner) {
        if (!$owner.HasExited) { Stop-Direct $owner }
        $owner.Dispose()
    }
    Remove-Item -LiteralPath $keyFile
}
