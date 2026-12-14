$adb = "C:\Users\boluc\AppData\Local\Android\Sdk\platform-tools\adb.exe"

Write-Host "--- Starting ADB Server ---"
& $adb start-server

$ip = "192.168.1.18"
$portA = "37603"
$portB = "39545"
$code = "337442"

Write-Host "`n--- Attempt 1: Pair on $portA, Connect on $portB ---"
$pair1 = & $adb pair "$ip`:$portA" $code 2>&1
Write-Host "Pair output: $pair1"

if ($pair1 -match "Successfully paired") {
    Write-Host "Successfully paired on $portA! Now connecting on $portB..."
    $conn1 = & $adb connect "$ip`:$portB" 2>&1
    Write-Host "Connect output: $conn1"
} else {
    Write-Host "`n--- Attempt 2: Pair on $portB, Connect on $portA ---"
    $pair2 = & $adb pair "$ip`:$portB" $code 2>&1
    Write-Host "Pair output: $pair2"
    
    if ($pair2 -match "Successfully paired") {
        Write-Host "Successfully paired on $portB! Now connecting on $portA..."
        $conn2 = & $adb connect "$ip`:$portA" 2>&1
        Write-Host "Connect output: $conn2"
    }
}

Write-Host "`n--- Listing Devices ---"
& $adb devices
