$adb = "C:\Users\boluc\AppData\Local\Android\Sdk\platform-tools\adb.exe"
$device = "192.168.1.9:38395"
$destDir = "C:\Users\boluc\.gemini\antigravity-ide\brain\bd5a3b7f-262d-422a-b5c2-2feb319c3dcb"

& $adb connect $device
Start-Sleep -Milliseconds 400

Write-Host "[1/5] Tapping CANCEL button on dialog at (703, 1625)..."
& $adb -s $device shell input tap 703 1625
Start-Sleep -Milliseconds 600

# Tab 1: Trang chủ
Write-Host "[2/5] Capturing Tab 1: Trang chủ (Home)..."
& $adb -s $device shell input tap 135 2050
Start-Sleep -Milliseconds 600
& $adb -s $device shell "screencap -p /data/local/tmp/tab1_cyber.png"
& $adb -s $device pull /data/local/tmp/tab1_cyber.png "$destDir\phone_cyber_home.png"

# Tab 2: Hướng dẫn
Write-Host "[3/5] Capturing Tab 2: Hướng dẫn (Intro)..."
& $adb -s $device shell input tap 405 2050
Start-Sleep -Milliseconds 600
& $adb -s $device shell "screencap -p /data/local/tmp/tab2_cyber.png"
& $adb -s $device pull /data/local/tmp/tab2_cyber.png "$destDir\phone_cyber_intro.png"

# Tab 3: Gói VIP
Write-Host "[4/5] Capturing Tab 3: Gói VIP (Premium)..."
& $adb -s $device shell input tap 675 2050
Start-Sleep -Milliseconds 600
& $adb -s $device shell "screencap -p /data/local/tmp/tab3_cyber.png"
& $adb -s $device pull /data/local/tmp/tab3_cyber.png "$destDir\phone_cyber_premium.png"

# Tab 4: Cài đặt
Write-Host "[5/5] Capturing Tab 4: Cài đặt (Settings)..."
& $adb -s $device shell input tap 945 2050
Start-Sleep -Milliseconds 600
& $adb -s $device shell "screencap -p /data/local/tmp/tab4_cyber.png"
& $adb -s $device pull /data/local/tmp/tab4_cyber.png "$destDir\phone_cyber_settings.png"

# Quay lại Trang chủ
& $adb -s $device shell input tap 135 2050
Write-Host "4 Cyber Neon tabs captured successfully!"
