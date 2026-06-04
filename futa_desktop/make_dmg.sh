#!/usr/bin/env bash
# Tạo .dmg installer kéo-thả từ FUTA Voice Studio.app (đã build sẵn bằng PyInstaller).
# Output: dist/FUTA-Voice-Studio-<version>.dmg
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/.." && pwd)"
APP="$REPO/dist/FUTA Voice Studio.app"
VERSION="${VERSION:-0.1.0}"
DMG="$REPO/dist/FUTA-Voice-Studio-${VERSION}.dmg"
STAGING="$REPO/dist/dmg_staging"
VOLNAME="FUTA Voice Studio"

[ -d "$APP" ] || { echo "ERROR: $APP not found — build .app trước"; exit 1; }
[ -f "$DMG" ] && rm "$DMG"
[ -d "$STAGING" ] && rm -rf "$STAGING"

# 1. Chuẩn bị thư mục staging với .app + symlink /Applications
mkdir -p "$STAGING"
echo "[dmg] Copy .app vào staging…"
cp -R "$APP" "$STAGING/"
ln -s /Applications "$STAGING/Applications"

# 2. Tạo .dmg nén UDZO (zlib, tương thích rộng)
echo "[dmg] Creating $DMG …"
hdiutil create \
  -volname "$VOLNAME" \
  -srcfolder "$STAGING" \
  -fs HFS+ \
  -format UDZO \
  -imagekey zlib-level=9 \
  -ov \
  "$DMG"

# 3. Cleanup
rm -rf "$STAGING"

echo
echo "✅ DMG created: $DMG"
ls -lh "$DMG"
