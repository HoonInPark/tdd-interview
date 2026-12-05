# Register a current-user logon task that pokes WSL so systemd stays up.
param(
    [string]$Distro = "Ubuntu-24.04",
    [string]$User = "changjoon",
    [string]$TaskName = "wsl-tdd-interview-keepalive"
)

$ErrorActionPreference = "Stop"

$wsl = Get-Command wsl.exe -ErrorAction SilentlyContinue
if (-not $wsl) {
    Write-Error "wsl.exe not found."
}

$argument = "-d $Distro -u $User --exec /bin/true"
$action = New-ScheduledTaskAction -Execute $wsl.Source -Argument $argument
$trigger = New-ScheduledTaskTrigger -AtLogOn
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null
Write-Output "Registered Scheduled Task '$TaskName': wsl.exe $argument"
