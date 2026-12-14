$adb = "C:\Users\boluc\AppData\Local\Android\Sdk\platform-tools\adb.exe"
$device = "192.168.1.9:38395"

Write-Host "[1/6] Connecting to $device..."
& $adb connect $device
Start-Sleep -Milliseconds 800

Write-Host "[2/6] Verifying device connection..."
& $adb devices

Write-Host "[3/6] Installing NextAI_AutoPlay_Agent_v2.5.0_CyberNeon.apk..."
& $adb -s $device install -r "dist\NextAI_AutoPlay_Agent_v2.5.0_CyberNeon.apk"

Write-Host "[4/6] Granting Accessibility & Overlay permissions..."
& $adb -s $device shell settings put secure enabled_accessibility_services com.truedevelopersstudio.automatictap.autoclicker/com.truedevelopersstudio.autoclicker.service.AutoClickService
& $adb -s $device shell settings put secure accessibility_enabled 1
& $adb -s $device shell appops set com.truedevelopersstudio.automatictap.autoclicker SYSTEM_ALERT_WINDOW allow

Write-Host "[5/6] Launching MainActivity..."
& $adb -s $device shell am force-stop com.truedevelopersstudio.automatictap.autoclicker
& $adb -s $device shell am start -n com.truedevelopersstudio.automatictap.autoclicker/com.truedevelopersstudio.autoclicker.activity.MainActivity
Start-Sleep -Seconds 2

Write-Host "[6/6] Capturing initial screenshot..."
& $adb -s $device exec-out screencap -p > "phone_cyber_home_raw.png"
Write-Host "Done launch & capture!"
