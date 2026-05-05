#Requires -RunAsAdministrator
<#
.SYNOPSIS
    StudentHelper Client – Intune Win32 App installer for student PCs
.DESCRIPTION
    Copies StudentHelper_client to C:\Program Files\StudentHelper_client,
    creates All-Users desktop and Start Menu shortcuts,
    and writes a registry detection entry for Intune.
.NOTES
    Customise $AppName, $Publisher, and $RegistryKey below to match your institution.

    Package this script alongside the StudentHelper_client\ folder and .env file:
        IntuneWinAppUtil.exe -c dist\StudentHelper_client -s StudentHelper_client.exe -o intunewin_output

    Intune install command:
        powershell.exe -ExecutionPolicy Bypass -File install_client.ps1

    Intune detection rule (Registry):
        Key:   HKLM\SOFTWARE\YourInstitution\StudentHelperClient
        Value: Version  (String = "1.0.0")
#>

[CmdletBinding()]
param(
    [string]$InstallDir = "C:\Program Files\StudentHelper_client",
    [string]$Version    = "1.0.0"
)

$ErrorActionPreference = "Stop"

# ── Customise these for your institution ──────────────────────────────────────
$AppName      = "StudentHelper"
$ExeName      = "StudentHelper_client.exe"
$Publisher    = "Your Institution"
$RegistryKey  = "HKLM:\SOFTWARE\YourInstitution\StudentHelperClient"
# ─────────────────────────────────────────────────────────────────────────────

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$SourceDir = Join-Path $ScriptDir "StudentHelper_client"

Write-Host "=== $AppName Client Installer v$Version ==="
Write-Host "Source : $SourceDir"
Write-Host "Target : $InstallDir"
Write-Host ""

# ── 1. Stop running instance (upgrade scenario) ───────────────────────────────
$proc = Get-Process -Name "StudentHelper_client" -ErrorAction SilentlyContinue
if ($proc) {
    Write-Host "Stopping running StudentHelper_client process..."
    $proc | Stop-Process -Force
    Start-Sleep -Seconds 2
}

# ── 2. Validate source ────────────────────────────────────────────────────────
if (-not (Test-Path $SourceDir)) {
    Write-Error "Source folder not found: $SourceDir"
    exit 1
}

# ── 3. Install application files ─────────────────────────────────────────────
if (Test-Path $InstallDir) {
    Write-Host "Removing previous installation..."
    Remove-Item $InstallDir -Recurse -Force
}

Write-Host "Copying application files..."
New-Item -ItemType Directory -Path $InstallDir -Force | Out-Null
Copy-Item -Path "$SourceDir\*" -Destination $InstallDir -Recurse -Force

# ── 4. Deploy .env configuration ──────────────────────────────────────────────
$EnvSource = Join-Path $ScriptDir ".env"
$EnvDest   = Join-Path $InstallDir ".env"

if (Test-Path $EnvSource) {
    Write-Host "Deploying .env configuration (SERVER_URL)..."
    Copy-Item $EnvSource $EnvDest -Force
} else {
    Write-Warning ".env not found alongside installer.`nCreate $EnvDest manually with:`nSERVER_URL=http://YOUR-SERVER-HOSTNAME:8000"
}

# ── 5. Desktop shortcut (All Users) ───────────────────────────────────────────
Write-Host "Creating desktop shortcut..."
$AppExe      = Join-Path $InstallDir $ExeName
$DesktopPath = "C:\Users\Public\Desktop\$AppName.lnk"
$WshShell    = New-Object -ComObject WScript.Shell
$Shortcut    = $WshShell.CreateShortcut($DesktopPath)
$Shortcut.TargetPath       = $AppExe
$Shortcut.WorkingDirectory = $InstallDir
$Shortcut.WindowStyle      = 1
$Shortcut.Description      = "$AppName – Student Learning Helper"
$Shortcut.IconLocation     = "$AppExe,0"
$Shortcut.Save()

# ── 6. Start Menu shortcut (All Users) ────────────────────────────────────────
Write-Host "Creating Start Menu shortcut..."
$StartMenuDir  = "C:\ProgramData\Microsoft\Windows\Start Menu\Programs"
$StartShortcut = $WshShell.CreateShortcut("$StartMenuDir\$AppName.lnk")
$StartShortcut.TargetPath       = $AppExe
$StartShortcut.WorkingDirectory = $InstallDir
$StartShortcut.WindowStyle      = 1
$StartShortcut.Description      = "$AppName – Student Learning Helper"
$StartShortcut.IconLocation     = "$AppExe,0"
$StartShortcut.Save()

# ── 7. Registry detection + uninstall entry ────────────────────────────────────
Write-Host "Writing registry entries..."

New-Item -Path $RegistryKey -Force | Out-Null
Set-ItemProperty -Path $RegistryKey -Name "Version"     -Value $Version
Set-ItemProperty -Path $RegistryKey -Name "InstallPath" -Value $InstallDir

$UninstallKey = "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\StudentHelperClient"
New-Item -Path $UninstallKey -Force | Out-Null
Set-ItemProperty -Path $UninstallKey -Name "DisplayName"     -Value "$AppName (Client)"
Set-ItemProperty -Path $UninstallKey -Name "DisplayVersion"  -Value $Version
Set-ItemProperty -Path $UninstallKey -Name "Publisher"       -Value $Publisher
Set-ItemProperty -Path $UninstallKey -Name "InstallLocation" -Value $InstallDir
Set-ItemProperty -Path $UninstallKey -Name "DisplayIcon"     -Value "$AppExe,0"
Set-ItemProperty -Path $UninstallKey -Name "NoModify"        -Value 1 -Type DWord
Set-ItemProperty -Path $UninstallKey -Name "NoRepair"        -Value 1 -Type DWord
Set-ItemProperty -Path $UninstallKey -Name "UninstallString" `
    -Value "powershell -ExecutionPolicy Bypass -Command `"Remove-Item '$InstallDir' -Recurse -Force; Remove-Item '$RegistryKey' -Recurse -Force; Remove-Item '$UninstallKey' -Recurse -Force; Remove-Item 'C:\Users\Public\Desktop\$AppName.lnk' -Force; Remove-Item 'C:\ProgramData\Microsoft\Windows\Start Menu\Programs\$AppName.lnk' -Force`""

Write-Host ""
Write-Host "=== Installation complete ==="
Write-Host "  Installed to : $InstallDir"
Write-Host "  Version      : $Version"
Write-Host ""
Write-Host "Intune detection: $RegistryKey  ->  Version = $Version"
exit 0
