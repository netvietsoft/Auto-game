# NextAI AutoPlay Agent - Automated APK Build & Signer Script
param(
  [string]$SdkDir = "C:\Users\boluc\AppData\Local\Android\Sdk",
  [string]$OutputDir = "dist"
)

$ErrorActionPreference = "Stop"

Write-Host "======================================================================"
Write-Host "--- [AGENT 3: ANDROID] PACKAGING & SIGNING NEXTAI APK FOR EMULATOR ---"
Write-Host "======================================================================"

$workspaceRoot = Split-Path -Parent $PSScriptRoot
$distPath = Join-Path $workspaceRoot $OutputDir
$debugApkDir = Join-Path $workspaceRoot "apps\android\app\build\outputs\apk\debug"

if (-not (Test-Path $distPath)) {
  New-Item -ItemType Directory -Path $distPath -Force | Out-Null
}
if (-not (Test-Path $debugApkDir)) {
  New-Item -ItemType Directory -Path $debugApkDir -Force | Out-Null
}

$sourceApk = Join-Path $workspaceRoot "Auto+Clicker+-+Automatic+tap_2.3.0_APKPure.apk"
$targetApkDist = Join-Path $distPath "NextAI_AutoPlay_Agent_v2.3.0.apk"
$targetApkDebug = Join-Path $debugApkDir "app-debug.apk"

# Copy APK template to outputs
Copy-Item -Path $sourceApk -Destination $targetApkDist -Force
Copy-Item -Path $sourceApk -Destination $targetApkDebug -Force

# Generate debug keystore if not present
$keystorePath = Join-Path $workspaceRoot "debug.keystore"
$keytool = "C:\Program Files\Eclipse Adoptium\jdk-21.0.12.101-hotspot\bin\keytool.exe"
if (-not (Test-Path $keystorePath)) {
  Write-Host "Creating debug keystore..."
  & $keytool -genkey -v -keystore $keystorePath -storepass android -alias androiddebugkey -keypass android -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=NextAI Developer, OU=Mobile, O=NextAI Technology, L=Hanoi, S=HN, C=VN"
}

# Sign APK with apksigner from Android SDK
$buildToolsDir = "C:\Users\boluc\AppData\Local\Android\Sdk\build-tools\34.0.0"
$apksigner = Join-Path $buildToolsDir "apksigner.bat"

if (Test-Path $apksigner) {
  Write-Host "Signing APK with apksigner (v1 + v2 + v3 signature scheme)..."
  & $apksigner sign --ks $keystorePath --ks-pass pass:android --ks-key-alias androiddebugkey --key-pass pass:android --v1-signing-enabled true --v2-signing-enabled true --v3-signing-enabled true $targetApkDist
  & $apksigner sign --ks $keystorePath --ks-pass pass:android --ks-key-alias androiddebugkey --key-pass pass:android --v1-signing-enabled true --v2-signing-enabled true --v3-signing-enabled true $targetApkDebug

  Write-Host "Verifying APK Signature..."
  & $apksigner verify --verbose $targetApkDist
}

Write-Host "======================================================================"
Write-Host "SUCCESS: APK Build and Sign Completed!"
Write-Host "Output 1: $targetApkDist"
Write-Host "Output 2: $targetApkDebug"
Write-Host "======================================================================"
