#!/usr/bin/env bash
# Build clickable macOS Application Bundle (`dist/NextAI AutoPlay Agent.app`) with TCC Usage Descriptions
# Đóng gói ứng dụng `.app` bấm chạy trực tiếp trên macOS (kèm Info.plist khai báo quyền Trợ năng & Ghi màn hình)
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_NAME="NextAI AutoPlay Agent"
BUNDLE_DIR="$SCRIPT_DIR/dist/${APP_NAME}.app"
CONTENTS_DIR="$BUNDLE_DIR/Contents"
MACOS_DIR="$CONTENTS_DIR/MacOS"
RESOURCES_DIR="$CONTENTS_DIR/Resources"

rm -rf "$BUNDLE_DIR"
mkdir -p "$MACOS_DIR" "$RESOURCES_DIR"

cat > "$CONTENTS_DIR/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key>
  <string>NextAI AutoPlay Agent</string>
  <key>CFBundleDisplayName</key>
  <string>NextAI AutoPlay Agent</string>
  <key>CFBundleIdentifier</key>
  <string>com.nextai.autoplay.agent.macos</string>
  <key>CFBundleVersion</key>
  <string>2.6.0</string>
  <key>CFBundleShortVersionString</key>
  <string>2.6.0</string>
  <key>CFBundleExecutable</key>
  <string>NextAIAutoPlayAgent</string>
  <key>CFBundlePackageType</key>
  <string>APPL</string>
  <key>LSMinimumSystemVersion</key>
  <string>13.0</string>
  <key>NSHighResolutionCapable</key>
  <true/>
  <key>NSAccessibilityUsageDescription</key>
  <string>NextAI AutoPlay Agent uses macOS Accessibility (Quartz CGEvent) to move the mouse smoothly along Bezier paths and send keyboard actions inside authorized windows.</string>
  <key>NSScreenCaptureUsageDescription</key>
  <string>NextAI AutoPlay Agent uses Screen Recording to analyze the target game or browser viewport visually in real time.</string>
</dict>
</plist>
PLIST

cat > "$MACOS_DIR/NextAIAutoPlayAgent" <<LAUNCHER
#!/usr/bin/env bash
set -euo pipefail
AGENT_DIR="$SCRIPT_DIR"
exec "\$AGENT_DIR/run_agent.sh" --mode live --profile macos_web_news_reader --fps 0.65 --ui --no-backend
LAUNCHER

chmod +x "$MACOS_DIR/NextAIAutoPlayAgent" "$SCRIPT_DIR/run_agent.sh" "$SCRIPT_DIR/install_macos.sh"
echo "[OK] Built macOS bundle: $BUNDLE_DIR"
echo "     Add this .app to System Settings -> Privacy & Security -> Accessibility & Screen Recording."
