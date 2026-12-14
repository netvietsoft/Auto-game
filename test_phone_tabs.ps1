$adb = "C:\Users\boluc\AppData\Local\Android\Sdk\platform-tools\adb.exe"
$device = "192.168.1.9:38395"
$pkg = "com.truedevelopersstudio.automatictap.autoclicker"

Write-Host "[1/7] Connecting ADB..."
& $adb connect $device
Start-Sleep -Milliseconds 500

Write-Host "[2/7] Granting permissions..."
& $adb -s $device shell settings put secure enabled_accessibility_services "$pkg/com.truedevelopersstudio.autoclicker.WorkerService"
& $adb -s $device shell settings put secure accessibility_enabled 1
& $adb -s $device shell appops set $pkg SYSTEM_ALERT_WINDOW allow

Write-Host "[3/7] Launching MainActivity (Cyber Neon UI)..."
& $adb -s $device shell am force-stop $pkg
& $adb -s $device shell am start -n "$pkg/com.truedevelopersstudio.autoclicker.activities.MainActivity"
Start-Sleep -Seconds 2

Write-Host "[4/7] Capturing Tab 1 (Home - Cyber Neon)..."
& $adb -s $device exec-out screencap -p > "phone_cyber_tab1_home.png"

# Tọa độ Bottom Bar:
# Giả sử màn hình điện thoại (VD: 1080x2340 hoặc tương đương)
# Lấy kích thước màn hình
$wmSize = & $adb -s $device shell wm size
Write-Host "Screen size: $wmSize"

# Chuyển sang Tab 2 (Intro)
Write-Host "[5/7] Clicking Tab 2 (Intro)..."
# Ta có thể click qua resource-id tab_intro hoặc tọa độ
& $adb -s $device shell uiautomator dump /data/local/tmp/dump.xml
& $adb -s $device shell cat /data/local/tmp/dump.xml > "phone_cyber_dump.xml"

Write-Host "Done dump & initial home capture!"
