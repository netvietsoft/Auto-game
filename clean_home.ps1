$adb = "C:\Users\boluc\AppData\Local\Android\Sdk\platform-tools\adb.exe"
$device = "192.168.1.9:38395"
$destDir = "C:\Users\boluc\.gemini\antigravity-ide\brain\bd5a3b7f-262d-422a-b5c2-2feb319c3dcb"

& $adb connect $device
Start-Sleep -Milliseconds 400

Write-Host "[1/6] Dismissing dialog by clicking CANCEL at (700, 1625)..."
& $adb -s $device shell input tap 700 1625
Start-Sleep -Milliseconds 800

# Dump UI của MainActivity sạch
Write-Host "[2/6] Dumping MainActivity clean UI..."
& $adb -s $device shell "uiautomator dump /data/local/tmp/dump_main.xml"
& $adb -s $device pull /data/local/tmp/dump_main.xml "$destDir\dump_main.xml"

# Chụp Tab 1: Home
Write-Host "[3/6] Capturing Clean Tab 1 (Home)..."
& $adb -s $device shell "screencap -p /data/local/tmp/tab1.png"
& $adb -s $device pull /data/local/tmp/tab1.png "$destDir\phone_cyber_home.png"

Write-Host "Home Tab captured cleanly!"
