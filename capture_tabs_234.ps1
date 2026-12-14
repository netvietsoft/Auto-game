$adb = "C:\Users\boluc\AppData\Local\Android\Sdk\platform-tools\adb.exe"
$device = "192.168.1.9:38395"
$destDir = "C:\Users\boluc\.gemini\antigravity-ide\brain\bd5a3b7f-262d-422a-b5c2-2feb319c3dcb"

& $adb connect $device
Start-Sleep -Milliseconds 400

# Tab 2: Intro
Write-Host "Capturing Tab 2: Intro & Guide..."
& $adb -s $device shell input tap 405 2050
Start-Sleep -Milliseconds 800
& $adb -s $device shell "screencap -p /data/local/tmp/tab2.png"
& $adb -s $device pull /data/local/tmp/tab2.png "$destDir\phone_cyber_intro.png"

# Tab 3: Premium
Write-Host "Capturing Tab 3: Premium..."
& $adb -s $device shell input tap 675 2050
Start-Sleep -Milliseconds 800
& $adb -s $device shell "screencap -p /data/local/tmp/tab3.png"
& $adb -s $device pull /data/local/tmp/tab3.png "$destDir\phone_cyber_premium.png"

# Tab 4: Settings
Write-Host "Capturing Tab 4: Settings..."
& $adb -s $device shell input tap 945 2050
Start-Sleep -Milliseconds 800
& $adb -s $device shell "screencap -p /data/local/tmp/tab4.png"
& $adb -s $device pull /data/local/tmp/tab4.png "$destDir\phone_cyber_settings.png"

# Return to Home Tab
& $adb -s $device shell input tap 135 2050

Write-Host "All 3 remaining tabs captured successfully!"
