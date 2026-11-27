#Requires -RunAsAdministrator
# JARVIS'i oturum acilinca yonetici yetkisiyle (UAC sormadan) baslatan zamanlanmis gorev kurar.
# Kullanim (yonetici PowerShell):  powershell -ExecutionPolicy Bypass -File scripts\setup_scheduler.ps1
# Kaldirmak icin:                  Unregister-ScheduledTask -TaskName JARVIS -Confirm:$false

$taskName = "JARVIS"
$root     = Split-Path -Parent $PSScriptRoot
$bat      = Join-Path $root "start_jarvis.bat"
$user     = "$env:USERDOMAIN\$env:USERNAME"

if (Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue) {
    Unregister-ScheduledTask -TaskName $taskName -Confirm:$false
    Write-Host "Eski '$taskName' gorevi kaldirildi."
}

$trigger   = New-ScheduledTaskTrigger -AtLogOn -User $user
$action    = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c `"$bat`"" -WorkingDirectory $root
$settings  = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
             -ExecutionTimeLimit ([TimeSpan]::Zero) -StartWhenAvailable -Hidden
$principal = New-ScheduledTaskPrincipal -UserId $user -RunLevel Highest -LogonType Interactive

Register-ScheduledTask -TaskName $taskName -Trigger $trigger -Action $action -Settings $settings `
    -Principal $principal -Description "JARVIS AI Desktop Assistant" -Force | Out-Null

Write-Host "Gorev kuruldu: $taskName  ->  $bat"
