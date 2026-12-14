$adb = "C:\Users\boluc\AppData\Local\Android\Sdk\platform-tools\adb.exe"
$device = "192.168.1.9:38395"
$destDir = "C:\Users\boluc\.gemini\antigravity-ide\brain\bd5a3b7f-262d-422a-b5c2-2feb319c3dcb"

& $adb connect $device
Start-Sleep -Milliseconds 400

# 1. Tab 1: Home
Write-Host "[1/4] Tab 1: Home at (135, 2100)..."
& $adb -s $device shell input tap 135 2100
Start-Sleep -Milliseconds 700
& $adb -s $device shell "screencap -p /data/local/tmp/tab1.png"
& $adb -s $device pull /data/local/tmp/tab1.png "$destDir\phone_cyber_home.png"

# 2. Tab 2: Intro
Write-Host "[2/4] Tab 2: Intro & Guide at (405, 2100)..."
& $adb -s $device shell input tap 405 2100
Start-Sleep -Milliseconds 700
& $adb -s $device shell "screencap -p /data/local/tmp/tab2.png"
& $adb -s $device pull /data/local/tmp/tab2.png "$destDir\phone_cyber_intro.png"

# 3. Tab 3: Premium
Write-Host "[3/4] Tab 3: Premium at (675, 2100)..."
& $adb -s $device shell input tap 675 2100
Start-Sleep -Milliseconds 700
& $adb -s $device shell "screencap -p /data/local/tmp/tab3.png"
& $adb -s $device pull /data/local/tmp/tab3.png "$destDir\phone_cyber_premium.png"

# 4. Tab 4: Settings
Write-Host "[4/4] Tab 4: Settings at (945, 2100)..."
& $adb -s $device shell input tap 945 2100
Start-Sleep -Milliseconds 700
& $adb -s $device shell "screencap -p /data/local/tmp/tab4.png"
& $adb -s $device pull /data/local/tmp/tab4.png "$destDir\phone_cyber_settings.png"

# Return to Home
& $adb -s $device shell input tap 135 2100
Write-Host "4 Cyber Neon tabs captured perfectly!"
