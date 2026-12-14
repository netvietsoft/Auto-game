$adb = "C:\Users\boluc\AppData\Local\Android\Sdk\platform-tools\adb.exe"
$device = "192.168.1.9:38395"
$destDir = "C:\Users\boluc\.gemini\antigravity-ide\brain\bd5a3b7f-262d-422a-b5c2-2feb319c3dcb"

& $adb connect $device
Start-Sleep -Milliseconds 400

Write-Host "Dumping fresh MainActivity UI hierarchy..."
& $adb -s $device shell "uiautomator dump /data/local/tmp/dump_fresh.xml"
& $adb -s $device pull /data/local/tmp/dump_fresh.xml "$destDir\dump_fresh.xml"

Write-Host "Done fresh dump!"
