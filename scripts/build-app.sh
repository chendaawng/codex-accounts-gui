#!/bin/bash
# Build "Codex Accounts.app" into ~/Applications.
# Paths are resolved from this script's location, so the repo can live anywhere.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
APP_DIR="$HOME/Applications/Codex Accounts.app"
VENV="$REPO_DIR/.venv"

if [ ! -d "$VENV" ]; then
  echo "==> 创建虚拟环境"
  python3 -m venv "$VENV"
  "$VENV/bin/python" -m pip install -q --upgrade pip
  "$VENV/bin/python" -m pip install -q -r "$REPO_DIR/requirements.txt"
fi

echo "==> 组装 $APP_DIR"
rm -rf "$APP_DIR"
mkdir -p "$APP_DIR/Contents/MacOS" "$APP_DIR/Contents/Resources"

cat > "$APP_DIR/Contents/MacOS/CodexAccounts" <<EOF
#!/bin/bash
exec "$VENV/bin/python" "$REPO_DIR/app.py"
EOF
chmod +x "$APP_DIR/Contents/MacOS/CodexAccounts"

cat > "$APP_DIR/Contents/Info.plist" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleName</key><string>Codex Accounts</string>
    <key>CFBundleDisplayName</key><string>Codex Accounts</string>
    <key>CFBundleIdentifier</key><string>io.github.codexaccounts.gui</string>
    <key>CFBundleVersion</key><string>1.0</string>
    <key>CFBundleShortVersionString</key><string>1.0</string>
    <key>CFBundlePackageType</key><string>APPL</string>
    <key>CFBundleExecutable</key><string>CodexAccounts</string>
    <key>CFBundleIconFile</key><string>icon</string>
    <key>CFBundleInfoDictionaryVersion</key><string>6.0</string>
    <key>LSMinimumSystemVersion</key><string>12.0</string>
    <key>NSHighResolutionCapable</key><true/>
</dict>
</plist>
EOF

if [ -f "$REPO_DIR/assets/icon.icns" ]; then
  cp "$REPO_DIR/assets/icon.icns" "$APP_DIR/Contents/Resources/icon.icns"
fi

xattr -dr com.apple.quarantine "$APP_DIR" 2>/dev/null || true
echo "==> 完成：$APP_DIR"
echo "    双击打开，或执行： open \"$APP_DIR\""
