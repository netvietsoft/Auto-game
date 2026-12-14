$adb = "C:\Users\boluc\AppData\Local\Android\Sdk\platform-tools\adb.exe"
$device = "192.168.1.9:38395"
$destDir = "C:\Users\boluc\.gemini\antigravity-ide\brain\bd5a3b7f-262d-422a-b5c2-2feb319c3dcb"
$pkg = "com.truedevelopersstudio.automatictap.autoclicker"

& $adb connect $device
Start-Sleep -Milliseconds 400

Write-Host "[1/6] Launching Auto Clicker via Launcher..."
& $adb -s $device shell "monkey -p $pkg -c android.intent.category.LAUNCHER 1"
Start-Sleep -Seconds 2

# Chụp kiểm tra màn hình hiện tại của App
& $adb -s $device shell "screencap -p /data/local/tmp/screen.png"
& $adb -s $device pull /data/local/tmp/screen.png "$destDir\phone_cyber_home.png"
Write-Host "Pulled Tab 1 Home"

# Dump UI để lấy chính xác vị trí 4 Tab
& $adb -s $device shell "uiautomator dump /data/local/tmp/dump_app.xml"
& $adb -s $device pull /data/local/tmp/dump_app.xml "$destDir\dump_app.xml"

Write-Host "Launching & initial dump complete!"
