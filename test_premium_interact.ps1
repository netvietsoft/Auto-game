$adb = "C:\Users\boluc\AppData\Local\Android\Sdk\platform-tools\adb.exe"
$device = "192.168.1.9:38395"
$destDir = "C:\Users\boluc\.gemini\antigravity-ide\brain\bd5a3b7f-262d-422a-b5c2-2feb319c3dcb"

& $adb connect $device
Start-Sleep -Milliseconds 400

# 1. Mở Tab Premium
Write-Host "Switching to Tab 3 Premium..."
& $adb -s $device shell input tap 675 2100
Start-Sleep -Milliseconds 600

# 2. Cuộn xuống để xem toàn bộ Plan, Feature checklist, CTA Button & AdMob banner
Write-Host "Scrolling down on Premium tab..."
& $adb -s $device shell input swipe 500 1800 500 1000 200
Start-Sleep -Milliseconds 700

& $adb -s $device shell "screencap -p /data/local/tmp/tab3_scrolled.png"
& $adb -s $device pull /data/local/tmp/tab3_scrolled.png "$destDir\phone_cyber_premium_scrolled.png"

# 3. Thử click chọn gói Lifetime ($49.99)
Write-Host "Selecting Lifetime Pro Plan..."
& $adb -s $device shell input tap 500 700
Start-Sleep -Milliseconds 600

& $adb -s $device shell "screencap -p /data/local/tmp/tab3_lifetime_selected.png"
& $adb -s $device pull /data/local/tmp/tab3_lifetime_selected.png "$destDir\phone_cyber_premium_lifetime.png"

# Quay lại Home
& $adb -s $device shell input tap 135 2100

Write-Host "Premium interaction test complete!"
