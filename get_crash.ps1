$adb = "C:\Users\boluc\AppData\Local\Android\Sdk\platform-tools\adb.exe"
$device = "192.168.1.9:38395"
& $adb connect $device
Start-Sleep -Milliseconds 500
& $adb -s $device logcat -d -t 500 | Select-String -Pattern "FATAL EXCEPTION|AndroidRuntime|Caused by:" -Context 0, 15
