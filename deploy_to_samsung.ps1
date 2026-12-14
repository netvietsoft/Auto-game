$ErrorActionPreference = "Stop"

$device = "192.168.1.18:39545"
$sdkDir = "C:\Users\boluc\AppData\Local\Android\Sdk"
$buildToolsDir = "$sdkDir\build-tools\34.0.0"
$androidJar = "$sdkDir\platforms\android-34\android.jar"
$adb = "$sdkDir\platform-tools\adb.exe"

Write-Host "=== [1/8] Verifying ADB connection to $device ===" -ForegroundColor Cyan
& $adb connect $device
$devList = & $adb devices
Write-Host $devList
$matched = ($devList | Where-Object { $_ -match [regex]::Escape($device) + "\s+device" })
if (-not $matched) {
    throw "Device $device is not connected/authorized!"
}

Write-Host "=== [2/8] Writing Java Sources ===" -ForegroundColor Cyan
node build_helpers.js

$scratchJava = "e:\DECOMPILER\APP\Auto\com.truedevelopersstudio.automatictap.autoclicker\scratch_java"
$srcDir = "$scratchJava\src\com\truedevelopersstudio\autoclicker\utils"
$binDir = "$scratchJava\bin"
$dexDir = "$scratchJava\dex"
$smaliOut = "$scratchJava\smali_out"

if (Test-Path $binDir) { Remove-Item -Recurse -Force $binDir }
if (Test-Path $dexDir) { Remove-Item -Recurse -Force $dexDir }
if (Test-Path $smaliOut) { Remove-Item -Recurse -Force $smaliOut }

New-Item -ItemType Directory -Force -Path $binDir | Out-Null
New-Item -ItemType Directory -Force -Path $dexDir | Out-Null
New-Item -ItemType Directory -Force -Path $smaliOut | Out-Null

Write-Host "=== [3/8] Compiling Java with javac ===" -ForegroundColor Cyan
& javac -source 1.8 -target 1.8 -bootclasspath $androidJar -d $binDir "$srcDir\LocaleHelper.java" "$srcDir\TabNavigationHelper.java"
if ($LASTEXITCODE -ne 0) { throw "javac failed" }

Write-Host "=== [4/8] Dexing with d8 & Disassembling to Smali ===" -ForegroundColor Cyan
$classFiles = Get-ChildItem -Recurse -Filter "*.class" $binDir | Select-Object -ExpandProperty FullName
& "$buildToolsDir\d8.bat" --output $dexDir $classFiles --lib $androidJar
if ($LASTEXITCODE -ne 0) { throw "d8 failed" }

$dummyZip = "$scratchJava\temp.zip"
$dummyApk = "$scratchJava\temp.apk"
if (Test-Path $dummyZip) { Remove-Item -Force $dummyZip }
if (Test-Path $dummyApk) { Remove-Item -Force $dummyApk }
Compress-Archive -Path "$dexDir\classes.dex" -DestinationPath $dummyZip
Move-Item $dummyZip $dummyApk
& java -jar tools\apktool.jar d $dummyApk -o $smaliOut -f
if ($LASTEXITCODE -ne 0) { throw "apktool decode failed" }

$destSmali = "e:\DECOMPILER\APP\Auto\com.truedevelopersstudio.automatictap.autoclicker\decompiled_apktool\smali_classes2\com\truedevelopersstudio\autoclicker\utils"
if (Test-Path $destSmali) { Remove-Item -Recurse -Force $destSmali }
New-Item -ItemType Directory -Force -Path $destSmali | Out-Null
Copy-Item -Path "$smaliOut\smali\com\truedevelopersstudio\autoclicker\utils\*.smali" -Destination $destSmali -Force

Write-Host "=== [5/8] Rebuilding APK with Apktool ===" -ForegroundColor Cyan
$unalignedApk = "e:\DECOMPILER\APP\Auto\com.truedevelopersstudio.automatictap.autoclicker\unaligned_v6.apk"
$signedApk = "e:\DECOMPILER\APP\Auto\com.truedevelopersstudio.automatictap.autoclicker\dist\NextAI_AutoPlay_Agent_v2.5.0_CyberNeon_signed.apk"

if (Test-Path $unalignedApk) { Remove-Item -Force $unalignedApk }
& java -jar tools\apktool.jar b decompiled_apktool -o $unalignedApk --use-aapt2
if ($LASTEXITCODE -ne 0) { throw "apktool build failed" }

Write-Host "=== [6/8] Zipaligning and Signing APK ===" -ForegroundColor Cyan
if (Test-Path $signedApk) { Remove-Item -Force $signedApk }
& "$buildToolsDir\zipalign.exe" -p -f 4 $unalignedApk $signedApk
if ($LASTEXITCODE -ne 0) { throw "zipalign failed" }

& "$buildToolsDir\apksigner.bat" sign --ks debug.keystore --ks-pass pass:android $signedApk
if ($LASTEXITCODE -ne 0) { throw "apksigner failed" }

Write-Host "=== [7/8] Installing APK on Real Device ($device) ===" -ForegroundColor Cyan
& $adb -s $device install -r $signedApk
if ($LASTEXITCODE -ne 0) { throw "adb install failed" }

Write-Host "=== [8/8] Granting Permissions & Launching App ===" -ForegroundColor Cyan
& $adb -s $device shell settings put secure enabled_accessibility_services com.truedevelopersstudio.automatictap.autoclicker/com.truedevelopersstudio.autoclicker.WorkerService
& $adb -s $device shell settings put secure accessibility_enabled 1
& $adb -s $device shell appops set com.truedevelopersstudio.automatictap.autoclicker SYSTEM_ALERT_WINDOW allow

& $adb -s $device shell am force-stop com.truedevelopersstudio.automatictap.autoclicker
& $adb -s $device shell am start -n com.truedevelopersstudio.automatictap.autoclicker/com.truedevelopersstudio.autoclicker.activities.SplashActivity
Start-Sleep -Seconds 3

Write-Host "=== Capturing Screenshot on Phone ===" -ForegroundColor Cyan
& $adb -s $device shell screencap -p /sdcard/phone_screen.png
& $adb -s $device pull /sdcard/phone_screen.png "phone_samsung_a075f_clean.png"

Write-Host "=== DEPLOYMENT COMPLETED SUCCESSFULLY ON $device! ===" -ForegroundColor Green
