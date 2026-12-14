$adb = "C:\Users\boluc\AppData\Local\Android\Sdk\platform-tools\adb.exe"
$device = "192.168.1.9:38395"
$pkg = "com.truedevelopersstudio.automatictap.autoclicker"

& $adb connect $device
Start-Sleep -Milliseconds 500

Write-Host "Checking current focus..."
& $adb -s $device shell "dumpsys window | grep -E 'mCurrentFocus|mFocusedApp'"

Write-Host "Checking recent logcat crash/errors..."
& $adb -s $device logcat -d -t 100 -s "AndroidRuntime" "AutoClicker" "NextAI"
