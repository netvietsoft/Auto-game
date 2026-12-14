$adb = "C:\Users\boluc\AppData\Local\Android\Sdk\platform-tools\adb.exe"
$destDir = "C:\Users\boluc\.gemini\antigravity-ide\brain\bd5a3b7f-262d-422a-b5c2-2feb319c3dcb"

# Tab 2
& $adb -s emulator-5554 shell input tap 375 1520
Start-Sleep -Milliseconds 600
& $adb -s emulator-5554 shell screencap -p /sdcard/tab2.png
& $adb -s emulator-5554 pull /sdcard/tab2.png "$destDir\tab2.png"

# Tab 3
& $adb -s emulator-5554 shell input tap 600 1520
Start-Sleep -Milliseconds 600
& $adb -s emulator-5554 shell screencap -p /sdcard/tab3.png
& $adb -s emulator-5554 pull /sdcard/tab3.png "$destDir\tab3.png"

# Tab 4
& $adb -s emulator-5554 shell input tap 825 1520
Start-Sleep -Milliseconds 600
& $adb -s emulator-5554 shell screencap -p /sdcard/tab4.png
& $adb -s emulator-5554 pull /sdcard/tab4.png "$destDir\tab4.png"

# Return to Tab 1
& $adb -s emulator-5554 shell input tap 150 1520

Write-Host "All tabs captured successfully!"
