# NextAI AutoPlay Agent - Complete Clean Rebuild & Verification Script
# TASK-043: Rebuild and Verify APK

$ErrorActionPreference = "Stop"

Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "--- [TASK-043] STARTING FULL APP REBUILD & VERIFICATION PIPELINE ---" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan

$workspaceRoot = "e:\DECOMPILER\APP\Auto\com.truedevelopersstudio.automatictap.autoclicker"
$sdkDir = "C:\Users\boluc\AppData\Local\Android\Sdk"
$buildToolsDir = "$sdkDir\build-tools\34.0.0"
$androidJar = "$sdkDir\platforms\android-34\android.jar"
$adb = "$sdkDir\platform-tools\adb.exe"
$aapt2 = "$buildToolsDir\aapt2.exe"
$zipalign = "$buildToolsDir\zipalign.exe"
$apksigner = "$buildToolsDir\apksigner.bat"
$apktoolJar = "$workspaceRoot\tools\apktool.jar"
$keystore = "$workspaceRoot\debug.keystore"

# 1. Environment & Pre-flight checks
Write-Host "`n[Step 1/7] Pre-flight Environment Check..." -ForegroundColor Yellow
if (-not (Test-Path $apktoolJar)) { throw "Missing apktool.jar at $apktoolJar" }
if (-not (Test-Path $androidJar)) { throw "Missing android.jar at $androidJar" }
if (-not (Test-Path $zipalign)) { throw "Missing zipalign at $zipalign" }
if (-not (Test-Path $apksigner)) { throw "Missing apksigner at $apksigner" }
if (-not (Test-Path $keystore)) { throw "Missing debug.keystore at $keystore" }
Write-Host "  -> All toolchain prerequisites present!" -ForegroundColor Green

# 2. Generate Java Sources
Write-Host "`n[Step 2/7] Generating Java helper sources via build_helpers.js..." -ForegroundColor Yellow
Set-Location $workspaceRoot
node build_helpers.js
if ($LASTEXITCODE -ne 0) { throw "build_helpers.js failed" }
Write-Host "  -> Sources generated in scratch_java!" -ForegroundColor Green

# 3. Compile Java with javac and convert to DEX
Write-Host "`n[Step 3/7] Compiling Java with javac & Dexing with d8..." -ForegroundColor Yellow
$scratchJava = "$workspaceRoot\scratch_java"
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

& javac -source 1.8 -target 1.8 -bootclasspath $androidJar -d $binDir "$srcDir\LocaleHelper.java" "$srcDir\TabNavigationHelper.java"
if ($LASTEXITCODE -ne 0) { throw "javac compilation failed" }

$classFiles = Get-ChildItem -Recurse -Filter "*.class" $binDir | Select-Object -ExpandProperty FullName
& "$buildToolsDir\d8.bat" --output $dexDir $classFiles --lib $androidJar
if ($LASTEXITCODE -ne 0) { throw "d8 dex conversion failed" }

# Disassemble classes.dex to Smali
$dummyZip = "$scratchJava\temp.zip"
$dummyApk = "$scratchJava\temp.apk"
if (Test-Path $dummyZip) { Remove-Item -Force $dummyZip }
if (Test-Path $dummyApk) { Remove-Item -Force $dummyApk }
Compress-Archive -Path "$dexDir\classes.dex" -DestinationPath $dummyZip
Move-Item $dummyZip $dummyApk
& java -jar $apktoolJar d $dummyApk -o $smaliOut -f
if ($LASTEXITCODE -ne 0) { throw "apktool baksmali disassembly failed" }

$destSmali = "$workspaceRoot\decompiled_apktool\smali_classes2\com\truedevelopersstudio\autoclicker\utils"
if (Test-Path $destSmali) { Remove-Item -Recurse -Force $destSmali }
New-Item -ItemType Directory -Force -Path $destSmali | Out-Null
Copy-Item -Path "$smaliOut\smali\com\truedevelopersstudio\autoclicker\utils\*.smali" -Destination $destSmali -Force
Write-Host "  -> Smali classes successfully compiled and injected into smali_classes2!" -ForegroundColor Green

# 4. Rebuild APK using apktool with AAPT2
Write-Host "`n[Step 4/7] Rebuilding APK package with Apktool (AAPT2)..." -ForegroundColor Yellow
$unalignedApk = "$workspaceRoot\unaligned_v6.apk"
if (Test-Path $unalignedApk) { Remove-Item -Force $unalignedApk }
& java -jar $apktoolJar b "$workspaceRoot\decompiled_apktool" -o $unalignedApk --use-aapt2
if ($LASTEXITCODE -ne 0) { throw "Apktool build failed" }
$unalignedSize = (Get-Item $unalignedApk).Length
Write-Host "  -> Rebuilt unaligned APK: $unalignedApk ($([math]::Round($unalignedSize / 1MB, 2)) MB)" -ForegroundColor Green

# 5. Zipalign (4-byte alignment)
Write-Host "`n[Step 5/7] Zipaligning APK to 4-byte boundaries..." -ForegroundColor Yellow
$signedApk = "$workspaceRoot\dist\NextAI_AutoPlay_Agent_v2.5.0_CyberNeon_signed.apk"
if (Test-Path $signedApk) { Remove-Item -Force $signedApk }
& $zipalign -p -f 4 $unalignedApk $signedApk
if ($LASTEXITCODE -ne 0) { throw "Zipalign failed" }
Write-Host "  -> Zipaligned successfully!" -ForegroundColor Green

# 6. Apksigner with debug.keystore
Write-Host "`n[Step 6/7] Signing APK with apksigner (v1 + v2 + v3 scheme)..." -ForegroundColor Yellow
& $apksigner sign --ks $keystore --ks-pass pass:android --v1-signing-enabled true --v2-signing-enabled true --v3-signing-enabled true $signedApk
if ($LASTEXITCODE -ne 0) { throw "Apksigner failed" }
Write-Host "  -> APK signed successfully!" -ForegroundColor Green

# 7. Verification & Manifest Inspection
Write-Host "`n[Step 7/7] Verifying Signature & Dumping Manifest Metadata..." -ForegroundColor Yellow
$verifyOutput = & $apksigner verify --verbose $signedApk
Write-Host $verifyOutput

$finalItem = Get-Item $signedApk
Write-Host "`n======================================================================" -ForegroundColor Green
Write-Host "BUILD SUCCESSFUL!" -ForegroundColor Green
Write-Host "File Path: $signedApk" -ForegroundColor Green
Write-Host "File Size: $([math]::Round($finalItem.Length / 1MB, 2)) MB ($($finalItem.Length) bytes)" -ForegroundColor Green
Write-Host "Last Modified: $($finalItem.LastWriteTime)" -ForegroundColor Green
Write-Host "======================================================================" -ForegroundColor Green

# Check ADB devices
Write-Host "`n--- CHECKING CONNECTED ADB DEVICES ---" -ForegroundColor Cyan
& $adb devices
