$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Start-NiveaBridge.ps1')
$id = [guid]'a12b34cd-36c5-4e22-a753-7a243639dfac'
$cfg = @{profileName='Fixture'; interfaceGuid=$id.ToString('D').ToUpperInvariant()}
$profiles = @{InterfaceIndex=7; Name='Fixture'}
$adapter = @{InterfaceGuid=$id.ToString('B'); ifIndex=7; Status='Up'; NdisPhysicalMedium=9}
$ip = @{InterfaceIndex=7; IPAddress='192.168.12.8'; AddressState='Preferred'; SkipAsSource=$false}

if ($adapter.InterfaceGuid -eq [guid]$cfg.interfaceGuid) { throw 'Fixture failed to reproduce the original GUID comparison.' }
foreach ($entry in @(
    @{Name='string with braces and case difference'; Adapter=$adapter.InterfaceGuid; Config=$cfg.interfaceGuid},
    @{Name='GUID object and string'; Adapter=$id; Config=$cfg.interfaceGuid},
    @{Name='bare string and GUID object'; Adapter=$id.ToString('D'); Config=$id},
    @{Name='braces on both sides'; Adapter=$id.ToString('B'); Config=$id.ToString('B').ToUpperInvariant()}
)) {
    $a=$adapter.Clone(); $c=$cfg.Clone()
    $a.InterfaceGuid=$entry.Adapter; $c.interfaceGuid=$entry.Config
    if ((Select-TrustedAddress $c $profiles $a $ip) -ne $ip.IPAddress) { throw "$($entry.Name) rejected" }
    Write-Output "PASS: $($entry.Name)"
}

foreach ($case in 'malformed config','empty GUID','malformed adapter','adapter down','different GUID',
                   'profile case','profile','public','ambiguous','wired','wrong interface','skip as source') {
    $a=$adapter.Clone(); $c=$cfg.Clone(); $p=$profiles.Clone(); $i=$ip.Clone(); $addresses=@($i)
    $errorPattern='Saved WLAN adapter is unavailable.*'
    switch ($case) {
        'malformed config' {$c.interfaceGuid='invalid'; $errorPattern='Invalid trusted WLAN interface GUID.*'}
        'empty GUID' {$c.interfaceGuid=[guid]::Empty; $errorPattern='Invalid trusted WLAN interface GUID.*'}
        'malformed adapter' {$a.InterfaceGuid='invalid'}
        'adapter down' {$a.Status='Down'}
        'different GUID' {$a.InterfaceGuid=[guid]::NewGuid()}
        'profile case' {$p.Name='fixture'; $errorPattern='Trusted network profile does not match.*'}
        profile {$p.Name='Other'; $errorPattern='Trusted network profile does not match.*'}
        public {$i.IPAddress='203.0.113.8'; $errorPattern='Expected one usable private IPv4*'}
        ambiguous {$addresses+=@($ip); $errorPattern='Expected one usable private IPv4*'}
        wired {$a.NdisPhysicalMedium=14}
        'wrong interface' {$i.InterfaceIndex=8; $errorPattern='Expected one usable private IPv4*'}
        'skip as source' {$i.SkipAsSource=$true; $errorPattern='Expected one usable private IPv4*'}
    }
    $failure=$null
    try { Select-TrustedAddress $c $p $a $addresses | Out-Null } catch { $failure=$_.Exception.Message }
    if (!$failure -or $failure -notlike $errorPattern) { throw "Unexpected binding outcome: $case" }
    Write-Output "PASS: rejected $case"
}
Write-Output 'PASS: trusted WLAN profile and private IPv4'

& {
    $Background = $true
    $CheckOnly = $false
    $script:networkReads = 0
    $stopSignal = New-Object PSObject
    $stopSignal | Add-Member ScriptMethod WaitOne { param($ms) if ($ms -ne 30000) { throw 'Wrong retry delay' }; return $false }
    function Get-CurrentTrustedAddress($Config) {
        $script:networkReads++
        $net = $profiles.Clone()
        if ($script:networkReads -le 2) { $net.Name='Untrusted fixture' }
        Select-TrustedAddress $Config $net $adapter $ip
    }
    if ((Wait-TrustedAddress $cfg) -ne $ip.IPAddress -or $script:networkReads -ne 3) { throw 'Trusted reconnect failed.' }
    Write-Output 'PASS: two untrusted network snapshots rejected; trusted WLAN retry selected only the approved address.'
}

# Limit discovery to fake installations. No machine PATH setting is modified.
$originalPath=$env:PATH
$originalAppData=$env:APPDATA
$root=Join-Path ([IO.Path]::GetTempPath()) ('Nivea-discovery-'+[guid]::NewGuid())
$onPath=Join-Path $root 'bin'
$npmDir=Join-Path $root 'appdata\npm'
$null=New-Item -ItemType Directory -Path $onPath,$npmDir
try {
    $env:PATH=$onPath
    $env:APPDATA=Split-Path $npmDir
    $command=New-Item -ItemType File -Path (Join-Path $onPath 'codex.cmd')
    if ((Resolve-CodexCommand) -ne $command.FullName) { throw 'PATH batch discovery failed.' }
    Remove-Item -LiteralPath $command.FullName
    $command=New-Item -ItemType File -Path (Join-Path $npmDir 'codex.cmd')
    if ((Resolve-CodexCommand) -ne $command.FullName) { throw 'Off-PATH npm discovery failed.' }
    Remove-Item -LiteralPath $command.FullName
    $command=New-Item -ItemType File -Path (Join-Path $onPath 'codex.exe')
    if ((Resolve-CodexCommand) -ne $command.FullName) { throw 'Native EXE discovery failed.' }
    Remove-Item -LiteralPath $command.FullName
    $failure=$null
    try { Resolve-CodexCommand | Out-Null } catch { $failure=$_.Exception.Message }
    if ($failure -notlike 'Codex CLI not found.*') { throw 'Missing CLI was not reported.' }
    Write-Output 'PASS: codex.cmd on PATH, npm off PATH, codex.exe fallback, missing CLI'
} finally {
    $env:PATH=$originalPath
    $env:APPDATA=$originalAppData
    foreach ($folder in $onPath,$npmDir) {
        foreach ($name in 'codex.cmd','codex.exe') {
            $file=Join-Path $folder $name
            if (Test-Path -LiteralPath $file -PathType Leaf) { Remove-Item -LiteralPath $file }
        }
        Remove-Item -LiteralPath $folder
    }
    Remove-Item -LiteralPath (Join-Path $root 'appdata')
    Remove-Item -LiteralPath $root
}
