# JARVIS masaustu kisayolu olusturur ve (istege bagli) Windows baslangicina ekler.
# Kullanim:  powershell -ExecutionPolicy Bypass -File scripts\setup_shortcut.ps1 [-Startup]
param([switch]$Startup)

$root    = Split-Path -Parent $PSScriptRoot
$bat     = Join-Path $root "start_jarvis.bat"
$icon    = Join-Path $root "assets\jarvis.ico"
$shell   = New-Object -ComObject WScript.Shell

function New-JarvisShortcut([string]$path) {
    $s = $shell.CreateShortcut($path)
    $s.TargetPath       = $bat
    $s.WorkingDirectory = $root
    $s.IconLocation     = $icon
    $s.WindowStyle      = 7   # simge durumunda
    $s.Description      = "JARVIS AI Desktop Assistant"
    $s.Save()
    Write-Host "Kisayol olusturuldu: $path"
}

New-JarvisShortcut (Join-Path ([Environment]::GetFolderPath("Desktop")) "JARVIS.lnk")

if ($Startup) {
    New-JarvisShortcut (Join-Path ([Environment]::GetFolderPath("Startup")) "JARVIS.lnk")
}
