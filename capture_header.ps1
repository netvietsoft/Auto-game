$adb = "C:\Users\boluc\AppData\Local\Android\Sdk\platform-tools\adb.exe"
$destDir = "C:\Users\boluc\.gemini\antigravity-ide\brain\bd5a3b7f-262d-422a-b5c2-2feb319c3dcb"

Start-Sleep -Seconds 1
& $adb -s emulator-5554 shell screencap -p /sdcard/fixed_header.png
& $adb -s emulator-5554 pull /sdcard/fixed_header.png ./fixed_header.png
Copy-Item ./fixed_header.png "$destDir\fixed_header.png" -Force

Write-Host "Screenshot captured successfully!"
