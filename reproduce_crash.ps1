$adb = "C:\Users\boluc\AppData\Local\Android\Sdk\platform-tools\adb.exe"
$device = "192.168.1.9:38395"
$pkg = "com.truedevelopersstudio.automatictap.autoclicker"

& $adb connect $device
Start-Sleep -Milliseconds 500

Write-Host "Clearing logcat..."
& $adb -s $device logcat -c

Write-Host "Launching SplashActivity..."
& $adb -s $device shell am start -n "$pkg/com.truedevelopersstudio.autoclicker.activities.SplashActivity"
Start-Sleep -Seconds 2

Write-Host "Dumping logcat..."
& $adb -s $device logcat -d > "crash_dump.txt"

Write-Host "Filtering exceptions..."
Get-Content "crash_dump.txt" | Select-String -Pattern "FATAL|AndroidRuntime|autoclicker|Caused by:" -Context 0, 10
