$ldConsole = "E:\LDPlayer\LDPlayer9\ldconsole.exe"
$ldAdb = "E:\LDPlayer\LDPlayer9\adb.exe"
$apk = "E:\DECOMPILER\APP\Auto\com.truedevelopersstudio.automatictap.autoclicker\dist\NextAI_AutoPlay_Agent_v2.3.0.apk"

Write-Host "1. Launching LDPlayer 9 visible on Desktop..."
& $ldConsole launch --index 0
Start-Sleep -Seconds 8

Write-Host "2. Checking status..."
$stat = & $ldConsole isrunning --index 0
Write-Host "Status: $stat"

Write-Host "3. Connecting ADB..."
& $ldAdb connect 127.0.0.1:5555
& $ldAdb devices

Write-Host "4. Installing APK into LDPlayer..."
& $ldConsole installapp --index 0 --filename $apk
Start-Sleep -Seconds 3

Write-Host "5. Running App..."
& $ldConsole runapp --index 0 --packagename "com.truedevelopersstudio.automatictap.autoclicker"

Write-Host "6. Syncing Device with Backend..."
$body = '{"deviceId":"ldplayer_01","deviceName":"LDPlayer 9 Visible GUI","platform":"android_emulator","appVersion":"2.3.0"}'
$res = Invoke-RestMethod -Uri "http://localhost:6000/api/v1/auth/sync-device" -Method Post -ContentType "application/json" -Body $body
Write-Host "Sync Result: $($res.license.status) - $($res.license.plan)"

Write-Host "ALL DONE! LDPlayer 9 is visible on Desktop and App is running."
