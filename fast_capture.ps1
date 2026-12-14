$adb = "C:\Users\boluc\AppData\Local\Android\Sdk\platform-tools\adb.exe"
$device = "192.168.1.9:38395"
$pkg = "com.truedevelopersstudio.automatictap.autoclicker"

& $adb connect $device
Start-Sleep -Milliseconds 400

Write-Host "[1/6] Waking & Unlocking..."
& $adb -s $device shell input keyevent KEYCODE_WAKEUP
& $adb -s $device shell input keyevent 82
& $adb -s $device shell input swipe 500 1800 500 400 150
Start-Sleep -Milliseconds 500

Write-Host "[2/6] Bring App to Foreground..."
& $adb -s $device shell am start -n "$pkg/com.truedevelopersstudio.autoclicker.activities.SplashActivity"
Start-Sleep -Seconds 1

Write-Host "[3/6] Tab 1: Home..."
& $adb -s $device shell input tap 135 2250
Start-Sleep -Milliseconds 500
& $adb -s $device shell screencap -p /sdcard/tab1_fast.png
& $adb -s $device pull /sdcard/tab1_fast.png "C:\Users\boluc\.gemini\antigravity-ide\brain\bd5a3b7f-262d-422a-b5c2-2feb319c3dcb\phone_cyber_home.png"

Write-Host "[4/6] Tab 2: Intro..."
& $adb -s $device shell input tap 405 2250
Start-Sleep -Milliseconds 500
& $adb -s $device shell screencap -p /sdcard/tab2_fast.png
& $adb -s $device pull /sdcard/tab2_fast.png "C:\Users\boluc\.gemini\antigravity-ide\brain\bd5a3b7f-262d-422a-b5c2-2feb319c3dcb\phone_cyber_intro.png"

Write-Host "[5/6] Tab 3: Premium..."
& $adb -s $device shell input tap 675 2250
Start-Sleep -Milliseconds 500
& $adb -s $device shell screencap -p /sdcard/tab3_fast.png
& $adb -s $device pull /sdcard/tab3_fast.png "C:\Users\boluc\.gemini\antigravity-ide\brain\bd5a3b7f-262d-422a-b5c2-2feb319c3dcb\phone_cyber_premium.png"

Write-Host "[6/6] Tab 4: Settings..."
& $adb -s $device shell input tap 945 2250
Start-Sleep -Milliseconds 500
& $adb -s $device shell screencap -p /sdcard/tab4_fast.png
& $adb -s $device pull /sdcard/tab4_fast.png "C:\Users\boluc\.gemini\antigravity-ide\brain\bd5a3b7f-262d-422a-b5c2-2feb319c3dcb\phone_cyber_settings.png"

# Return to Home
& $adb -s $device shell input tap 135 2250
Write-Host "All 4 fast captures done!"
