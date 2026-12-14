$adb = "C:\Users\boluc\AppData\Local\Android\Sdk\platform-tools\adb.exe"
$device = "192.168.1.9:38395"
$pkg = "com.truedevelopersstudio.automatictap.autoclicker"
$svc = "com.truedevelopersstudio.automatictap.autoclicker/com.truedevelopersstudio.autoclicker.WorkerService"

& $adb connect $device
Start-Sleep -Milliseconds 400

Write-Host "Setting accessibility service..."
& $adb -s $device shell "settings put secure enabled_accessibility_services $svc"
& $adb -s $device shell "settings put secure accessibility_enabled 1"

Write-Host "Re-launching App..."
& $adb -s $device shell "monkey -p $pkg -c android.intent.category.LAUNCHER 1"
Start-Sleep -Seconds 2

& $adb -s $device shell "screencap -p /data/local/tmp/tab1_active.png"
& $adb -s $device pull /data/local/tmp/tab1_active.png "C:\Users\boluc\.gemini\antigravity-ide\brain\bd5a3b7f-262d-422a-b5c2-2feb319c3dcb\phone_cyber_home.png"
Write-Host "Pulled home screenshot!"
