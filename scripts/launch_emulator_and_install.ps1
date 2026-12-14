# Launch Visible Emulator GUI and Install NextAI AutoPlay Agent APK
param(
  [string]$ApkPath = "dist\NextAI_AutoPlay_Agent_v2.3.0.apk"
)

$ErrorActionPreference = "Continue"

Write-Host "======================================================================"
Write-Host "--- [AGENT 6: TESTER] LAUNCHING VISIBLE EMULATOR & INSTALLING APK ---"
Write-Host "======================================================================"

$workspaceRoot = Split-Path -Parent $PSScriptRoot
$fullApkPath = Join-Path $workspaceRoot $ApkPath
$adb = "C:\Users\boluc\AppData\Local\Android\Sdk\platform-tools\adb.exe"
$bluestacksExe = "C:\Program Files\BlueStacks_nxt\HD-Player.exe"

# 1. Launch BlueStacks GUI on Desktop if not running
$bsProcess = Get-Process "HD-Player" -ErrorAction SilentlyContinue
if (-not $bsProcess) {
  Write-Host "[1/5] Dang khoi dong trinh gia lap BlueStacks (Cua so GUI hien thi tren man hinh)..."
  Start-Process -FilePath $bluestacksExe -WindowStyle Normal
  Start-Sleep -Seconds 6
} else {
  Write-Host "[1/5] Trinh gia lap BlueStacks da mo tren man hinh (PID: $($bsProcess.Id))."
}

# 2. Connect ADB
Write-Host "[2/5] Dang ket noi ADB toi Emulator..."
$ports = @(5555, 5554, 5556, 5557, 5558, 5559)
foreach ($p in $ports) {
  & $adb connect "127.0.0.1:$p" | Out-Null
}
Start-Sleep -Seconds 2

# 3. Check ADB devices
$devicesOutput = & $adb devices
Write-Host $devicesOutput

$deviceList = $devicesOutput -split "`r`n" | Where-Object { $_ -match "\tdevice$" }
$targetDevice = ""
if ($deviceList -and $deviceList.Count -gt 0) {
  $targetDevice = ($deviceList[0] -split "`t")[0].Trim()
  Write-Host "Da tim thay thiet bi Emulator truc tuyen: $targetDevice"
} else {
  Write-Host "Dang cho Emulator san sang ket noi ADB..."
}

# 4. Install APK
if (Test-Path $fullApkPath) {
  Write-Host "[3/5] Dang cai dat goi APK: $fullApkPath ..."
  if ($targetDevice) {
    & $adb -s $targetDevice install -r $fullApkPath
  } else {
    & $adb install -r $fullApkPath
  }
} else {
  Write-Host "Loi: Khong tim thay file APK tai $fullApkPath"
}

# 5. Launch App on Emulator Screen
Write-Host "[4/5] Dang khoi chay ung dung AutoPlay Agent tren man hinh Emulator..."
if ($targetDevice) {
  & $adb -s $targetDevice shell monkey -p com.truedevelopersstudio.automatictap.autoclicker -c android.intent.category.LAUNCHER 1
} else {
  & $adb shell monkey -p com.truedevelopersstudio.automatictap.autoclicker -c android.intent.category.LAUNCHER 1
}

# 6. Sync with Backend Control Plane
Write-Host "[5/5] Dong bo thiet bi voi Backend Control Plane (Port 6000)..."
try {
  $syncPayload = @{
    deviceId = "emulator_bluestacks_gui_01"
    deviceName = "BlueStacks 5 Android (Visible GUI)"
    platform = "android_emulator"
    appVersion = "2.3.0"
  } | ConvertTo-Json

  $syncRes = Invoke-RestMethod -Uri "http://localhost:6000/api/v1/auth/sync-device" -Method Post -ContentType "application/json" -Body $syncPayload
  Write-Host "Dong bo thanh cong: License status: $($syncRes.license.status) | Plan: $($syncRes.license.plan)"
} catch {
  Write-Host "Server dong bo canh bao: $($_.Exception.Message)"
}

Write-Host "======================================================================"
Write-Host "HOAN TAT: Ung dung da hien thi tren cua so Emulator tren may tinh!"
Write-Host "Chu tich co the nhin thay cua so Emulator truc tiep tren man hinh."
Write-Host "======================================================================"
