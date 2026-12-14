$adb = "C:\Users\boluc\AppData\Local\Android\Sdk\platform-tools\adb.exe"
$device = "192.168.1.9:38395"
$pkg = "com.truedevelopersstudio.automatictap.autoclicker"

Write-Host "Re-capturing pure binary PNGs..."
& $adb connect $device
Start-Sleep -Milliseconds 500

# Tab 1: Home
& $adb -s $device shell input tap 135 2250
Start-Sleep -Milliseconds 600
& $adb -s $device shell screencap /sdcard/tab1.png
& $adb -s $device pull /sdcard/tab1.png "C:\Users\boluc\.gemini\antigravity-ide\brain\bd5a3b7f-262d-422a-b5c2-2feb319c3dcb\phone_cyber_home.png"

# Tab 2: Intro
& $adb -s $device shell input tap 405 2250
Start-Sleep -Milliseconds 600
& $adb -s $device shell screencap /sdcard/tab2.png
& $adb -s $device pull /sdcard/tab2.png "C:\Users\boluc\.gemini\antigravity-ide\brain\bd5a3b7f-262d-422a-b5c2-2feb319c3dcb\phone_cyber_intro.png"

# Tab 3: Premium
& $adb -s $device shell input tap 675 2250
Start-Sleep -Milliseconds 600
& $adb -s $device shell screencap /sdcard/tab3.png
& $adb -s $device pull /sdcard/tab3.png "C:\Users\boluc\.gemini\antigravity-ide\brain\bd5a3b7f-262d-422a-b5c2-2feb319c3dcb\phone_cyber_premium.png"

# Tab 4: Settings
& $adb -s $device shell input tap 945 2250
Start-Sleep -Milliseconds 600
& $adb -s $device shell screencap /sdcard/tab4.png
& $adb -s $device pull /sdcard/tab4.png "C:\Users\boluc\.gemini\antigravity-ide\brain\bd5a3b7f-262d-422a-b5c2-2feb319c3dcb\phone_cyber_settings.png"

# Back to Home
& $adb -s $device shell input tap 135 2250

Write-Host "Binary PNG pull complete!"
