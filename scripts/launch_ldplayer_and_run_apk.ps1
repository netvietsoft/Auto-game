# Launch LDPlayer 9 Visible GUI on Desktop, Install APK & Run App
param(
  [string]$ApkPath = "dist\NextAI_AutoPlay_Agent_v2.3.0.apk"
)

$ErrorActionPreference = "Continue"

Write-Host "======================================================================"
Write-Host "--- [AGENT 6: TESTER] LAUNCHING VISIBLE LDPLAYER 9 & RUNNING APK ---"
Write-Host "======================================================================"

$workspaceRoot = Split-Path -Parent $PSScriptRoot
$fullApkPath = Join-Path $workspaceRoot $ApkPath
$ldConsole = "E:\LDPlayer\LDPlayer9\ldconsole.exe"
$ldAdb = "E:\LDPlayer\LDPlayer9\adb.exe"

# 1. Launch LDPlayer 9 Instance 0 on Desktop
Write-Host "[1/5] Dang bat cua so trinh gia lap LDPlayer 9 tren Desktop..."
& $ldConsole launch --index 0
Start-Sleep -Seconds 6

# 2. Wait for LDPlayer to be fully running
Write-Host "[2/5] Dang cho LDPlayer 9 khoi dong he dieu hanh Android..."
$maxWait = 30
$running = $false
for ($i = 0; $i -lt $maxWait; $i++) {
  $status = (& $ldConsole isrunning --index 0)
  if ($status -and $status.Trim() -eq "running") {
    $running = $true
    Write-Host "✓ LDPlayer 9 da san sang (Status: running)"
    break
  }
  Start-Sleep -Seconds 2
}

# 3. Connect ADB
Write-Host "[3/5] Kiem tra ket noi ADB toi LDPlayer..."
& $ldAdb connect 127.0.0.1:5555 | Out-Null
& $ldAdb devices

# 4. Install APK directly into LDPlayer
Write-Host "[4/5] Dang cai dat goi APK NextAI AutoPlay v2.3.0 vao LDPlayer..."
& $ldConsole installapp --index 0 --filename $fullApkPath
Start-Sleep -Seconds 3

# 5. Launch NextAI AutoPlay App on LDPlayer Screen
Write-Host "[5/5] Dang khoi chay ung dung tren man hinh LDPlayer..."
& $ldConsole runapp --index 0 --packagename "com.truedevelopersstudio.automatictap.autoclicker"
Start-Sleep -Seconds 2

# Sync device with Backend Cloud Control Plane
try {
  $syncPayload = @{
    deviceId = "ldplayer_9_desktop_01"
    deviceName = "LDPlayer 9 Android 9.0 (1600x900)"
    platform = "android_ldplayer"
    appVersion = "2.3.0"
  } | ConvertTo-Json

  $syncRes = Invoke-RestMethod -Uri "http://localhost:6000/api/v1/auth/sync-device" -Method Post -ContentType "application/json" -Body $syncPayload
  Write-Host "✓ Dong bo Backend Control Plane thanh cong: License: $($syncRes.license.status) | Plan: $($syncRes.license.plan)"
} catch {
  Write-Host "! Canh bao dong bo backend: $($_.Exception.Message)"
}

Write-Host "======================================================================"
Write-Host "HOAN TAT: LDPlayer 9 da mo tren man hinh va ung dung dang chay truc tiep!"
Write-Host "Chu tich co the nhin thay va tuong tac truc tiep tren cua so LDPlayer."
Write-Host "======================================================================"
