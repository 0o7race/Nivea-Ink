param([switch]$Authorize)
$ErrorActionPreference='Stop'
try {
    Add-Type -AssemblyName System.Runtime.WindowsRuntime
    $locatorType=[Windows.Devices.Geolocation.Geolocator,Windows.Devices.Geolocation,ContentType=WindowsRuntime]
    $posType=[Windows.Devices.Geolocation.Geoposition,Windows.Devices.Geolocation,ContentType=WindowsRuntime]
    $convert=[System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
    function AwaitResult($op,$type) {
        $task=$convert.MakeGenericMethod($type).Invoke($null,@($op))
        if (!$task.Wait(25000)) { throw 'timeout' }
        $task.Result
    }
    if ($Authorize) {
        $access=AwaitResult ($locatorType::RequestAccessAsync()) ([Windows.Devices.Geolocation.GeolocationAccessStatus,Windows.Devices.Geolocation,ContentType=WindowsRuntime])
        if ($access -ne 'Allowed') { throw 'denied' }
        Write-Output 'Windows location permission allowed.'
        exit 0
    }
    if (![Console]::IsOutputRedirected) { throw 'private pipe required' }
    $g=$locatorType::new()
    $point=AwaitResult ($g.GetGeopositionAsync([TimeSpan]::FromMinutes(5),[TimeSpan]::FromSeconds(18))) $posType
    $c=$point.Coordinate
    @{lat=$c.Point.Position.Latitude; lon=$c.Point.Position.Longitude; at=$c.Timestamp.ToUnixTimeSeconds()} | ConvertTo-Json -Compress
} catch { [Console]::Error.WriteLine('Windows location unavailable. Check Settings > Privacy & security > Location (desktop apps).'); exit 1 }

