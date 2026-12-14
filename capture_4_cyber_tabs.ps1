$adb = "C:\Users\boluc\AppData\Local\Android\Sdk\platform-tools\adb.exe"
$device = "192.168.1.9:38395"
$destDir = "C:\Users\boluc\.gemini\antigravity-ide\brain\bd5a3b7f-262d-422a-b5c2-2feb319c3dcb"

& $adb connect $device
Start-Sleep -Milliseconds 400

Write-Host "[1/5] Closing accessibility dialog (click CANCEL or BACK)..."
& $adb -s $device shell input keyevent 4
Start-Sleep -Milliseconds 600

# Tab 1: Home
Write-Host "[2/5] Capturing Tab 1: Home..."
& $adb -s $device shell input tap 135 2200
Start-Sleep -Milliseconds 600
& $adb -s $device shell "screencap -p /data/local/tmp/tab1.png"
& $adb -s $device pull /data/local/tmp/tab1.png "$destDir\phone_cyber_home.png"

# Tab 2: Intro
Write-Host "[3/5] Capturing Tab 2: Intro..."
& $adb -s $device shell input tap 405 2200
Start-Sleep -Milliseconds 600
& $adb -s $device shell "screencap -p /data/local/tmp/tab2.png"
& $adb -s $device pull /data/local/tmp/tab2.png "$destDir\phone_cyber_intro.png"

# Tab 3: Premium
Write-Host "[4/5] Capturing Tab 3: Premium..."
& $adb -s $device shell input tap 675 2200
Start-Sleep -Milliseconds 600
& $adb -s $device shell "screencap -p /data/local/tmp/tab3.png"
& $adb -s $device pull /data/local/tmp/tab3.png "$destDir\phone_cyber_premium.png"

# Tab 4: Settings
Write-Host "[5/5] Capturing Tab 4: Settings..."
& $adb -s $device shell input tap 945 2200
Start-Sleep -Milliseconds 600
& $adb -s $device shell "screencap -p /data/local/tmp/tab4.png"
& $adb -s $device pull /data/local/tmp/tab4.png "$destDir\phone_cyber_settings.png"

# Return to Home
& $adb -s $device shell input tap 135 2200

Write-Host "4 Cyber Neon tabs captured successfully!"
