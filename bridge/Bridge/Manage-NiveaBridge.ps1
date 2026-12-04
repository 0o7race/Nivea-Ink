[CmdletBinding()]
param(
    [Parameter(Position=0)][ValidateSet('Install','Uninstall','Status','Start','Stop','Restart')]
    [string]$Action = 'Status',
    [string]$Settings = (Join-Path $env:LOCALAPPDATA 'NiveaInk\Bridge\settings.json'),
    [guid]$TestId = [guid]::Empty
)
$ErrorActionPreference = 'Stop'
$sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$name = "Nivea Ink Bridge - $sid"
if ($TestId -ne [guid]::Empty) { $name += " - Test $TestId" }
$description = 'Nivea Ink Bridge - per-user background launcher'
$pythonw = Join-Path $PSScriptRoot '.venv\Scripts\pythonw.exe'
$runner = Join-Path $PSScriptRoot 'background.py'
$service = New-Object -ComObject Schedule.Service
$service.Connect()
$folder = $service.GetFolder('\')
try { $task = $folder.GetTask($name) } catch {
    if ($_.Exception.GetBaseException().HResult -ne -2147024894) { throw }
    $task = $null
}
if ($task) {
    $installed = $task.Definition
    if ($installed.RegistrationInfo.Description -ne $description -or $installed.Actions.Count -ne 1 -or
        $installed.Actions.Item(1).Path -ne $pythonw -or $installed.Actions.Item(1).WorkingDirectory -ne $PSScriptRoot) {
        throw 'Existing task belongs to another installation. Manage it from its original directory.'
    }
}
function Stop-ManagedTask {
    # Disable first so a pending scheduler retry cannot undo an intentional stop.
    $task.Enabled = $false
    $deadline = [Diagnostics.Stopwatch]::StartNew()
    while ($task.GetInstances(0).Count -gt 0) {
        try { & (Join-Path $PSScriptRoot 'Start-NiveaBridge.ps1') -Stop } catch {
            if ($_.Exception.Message -ne 'This Bridge launcher is not running.') { throw }
        }
        if ($deadline.Elapsed.TotalSeconds -gt 45) { throw 'Graceful stop timed out; task remains disabled.' }
        Start-Sleep -Milliseconds 250
    }
}
if ($Action -eq 'Install') {
    $config = (Get-Item -LiteralPath $Settings).FullName
    $arguments = '-I -B "' + $runner + '" "' + $config + '"'
    if ($task) {
        if ($installed.Actions.Item(1).Arguments -ne $arguments) { throw 'Uninstall before changing settings path.' }
        Write-Output 'Already installed.'
        return
    }
    if (!(Test-Path -LiteralPath $pythonw -PathType Leaf)) { throw 'Run setup.bat in this Bridge directory first.' }
    & (Join-Path $PSScriptRoot '.venv\Scripts\python.exe') -B (Join-Path $PSScriptRoot 'bridge.py') --help | Out-Null
    if ($LASTEXITCODE) { throw 'Bridge dependency check failed. Run setup.bat.' }
    $definition = $service.NewTask(0)
    $definition.RegistrationInfo.Description = $description
    $definition.Principal.UserId = $sid
    $definition.Principal.LogonType = 3 # InteractiveToken
    $definition.Principal.RunLevel = 0 # LeastPrivilege
    $trigger = $definition.Triggers.Create(9) # Logon
    $trigger.UserId = $sid
    $trigger.Delay = 'PT10S'
    # A failed on-demand Run is not reliably replayed by RestartOnFailure.
    # The same interactive task also gets a low-frequency liveness trigger.
    $recovery = $definition.Triggers.Create(1) # Time
    $recovery.StartBoundary = [DateTimeOffset]::Now.AddMinutes(2).ToString("yyyy-MM-dd'T'HH:mm:sszzz")
    $recovery.Repetition.Interval = 'PT2M'
    $exec = $definition.Actions.Create(0)
    $exec.Path = $pythonw
    $exec.Arguments = $arguments
    $exec.WorkingDirectory = $PSScriptRoot
    $options = $definition.Settings
    $options.MultipleInstances = 2 # IgnoreNew
    $options.ExecutionTimeLimit = 'PT0S'
    $options.DisallowStartIfOnBatteries = $false
    $options.StopIfGoingOnBatteries = $false
    $options.StartWhenAvailable = $true
    $options.RestartInterval = 'PT1M'
    $options.RestartCount = 10
    # TASK_CREATE fails on collision. No password or pairing material is registered.
    $null = $folder.RegisterTaskDefinition($name, $definition, 2, $sid, $null, 3)
    Write-Output 'Installed. Start now with Start, or allow the next logon/recovery trigger.'
    return
}
if (!$task) {
    if ($Action -in @('Status','Uninstall','Stop')) { Write-Output 'Not installed.'; return }
    throw 'Install the background task first.'
}
switch ($Action) {
    'Status' {
        $states = @('Unknown','Disabled','Queued','Ready','Running')
        Write-Output ("Task: {0}; enabled: {1}; instances: {2}; last result: {3}; last run: {4}" -f
            $states[[int]$task.State], $task.Enabled, $task.GetInstances(0).Count, $task.LastTaskResult, $task.LastRunTime)
    }
    'Stop' { Stop-ManagedTask; Write-Output 'Stopped. Automatic startup paused until Start.' }
    'Uninstall' { Stop-ManagedTask; $folder.DeleteTask($name, 0); Write-Output 'Uninstalled.' }
    { $_ -in @('Start','Restart') } {
        if ($Action -eq 'Restart') { Stop-ManagedTask }
        $task.Enabled = $true
        if ($task.GetInstances(0).Count -eq 0) { $null = $task.Run($null) }
        Write-Output 'Start requested. Use Status and logs/background.log to check readiness.'
    }
}
