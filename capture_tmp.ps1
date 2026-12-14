$adb = "C:\Users\boluc\AppData\Local\Android\Sdk\platform-tools\adb.exe"
$device = "192.168.1.9:38395"
$destDir = "C:\Users\boluc\.gemini\antigravity-ide\brain\bd5a3b7f-262d-422a-b5c2-2feb319c3dcb"

& $adb connect $device
Start-Sleep -Milliseconds 400

Write-Host "Unlocking..."
& $adb -s $device shell input keyevent 82
& $adb -s $device shell input swipe 500 1800 500 400 150
Start-Sleep -Milliseconds 400

function Capture-Tab($tabName, $tapX, $tapY, $outFile) {
    Write-Host "Capturing $tabName at ($tapX, $tapY)..."
    & $adb -s $device shell input tap $tapX $tapY
    Start-Sleep -Milliseconds 700
    & $adb -s $device shell "screencap -p /data/local/tmp/screen.png"
    & $adb -s $device pull /data/local/tmp/screen.png "$destDir\$outFile"
    Write-Host "Saved $outFile"
}

Capture-Tab "Tab 1: Home" 135 2250 "phone_cyber_home.png"
Capture-Tab "Tab 2: Intro" 405 2250 "phone_cyber_intro.png"
Capture-Tab "Tab 3: Premium" 675 2250 "phone_cyber_premium.png"
Capture-Tab "Tab 4: Settings" 945 2250 "phone_cyber_settings.png"

# Return to Home
& $adb -s $device shell input tap 135 2250
Write-Host "All tabs captured to $destDir!"
