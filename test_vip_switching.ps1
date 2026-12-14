$adb = "C:\Users\boluc\AppData\Local\Android\Sdk\platform-tools\adb.exe"

Write-Host "1. Tap Tab 3 (VIP)"
& $adb -s emulator-5554 shell input tap 600 1520
Start-Sleep -Seconds 1
& $adb -s emulator-5554 shell screencap -p /sdcard/vip_tab.png
& $adb -s emulator-5554 pull /sdcard/vip_tab.png ./vip_tab_initial.png

Write-Host "2. Tap Weekly Pro (450, 920)"
& $adb -s emulator-5554 shell input tap 450 920
Start-Sleep -Seconds 1
& $adb -s emulator-5554 shell screencap -p /sdcard/vip_weekly.png
& $adb -s emulator-5554 pull /sdcard/vip_weekly.png ./vip_weekly.png

Write-Host "3. Tap Lifetime Pro (450, 1230)"
& $adb -s emulator-5554 shell input tap 450 1230
Start-Sleep -Seconds 1
& $adb -s emulator-5554 shell screencap -p /sdcard/vip_lifetime.png
& $adb -s emulator-5554 pull /sdcard/vip_lifetime.png ./vip_lifetime.png

Write-Host "4. Scroll down to see CTA"
& $adb -s emulator-5554 shell input swipe 450 1300 450 600 300
Start-Sleep -Seconds 1
& $adb -s emulator-5554 shell screencap -p /sdcard/vip_cta.png
& $adb -s emulator-5554 pull /sdcard/vip_cta.png ./vip_cta.png

Write-Host "5. Tap CTA button (450, 1275)"
& $adb -s emulator-5554 shell input tap 450 1275
Start-Sleep -Seconds 1
& $adb -s emulator-5554 shell screencap -p /sdcard/vip_dialog.png
& $adb -s emulator-5554 pull /sdcard/vip_dialog.png ./vip_dialog.png

Write-Host "Done!"
