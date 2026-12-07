#!/bin/sh
# Echo installer for Linux. This file carries the app inside it: run it and Echo is installed for you (no sudo).
#   sh echo-installer-linux.run            install
#   sh echo-installer-linux.run --uninstall
set -e
APP="${XDG_DATA_HOME:-$HOME/.local/share}/echo-app"
BIN="$HOME/.local/bin"
DESK="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ICONS="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/256x256/apps"

if [ "$1" = "--uninstall" ]; then
  rm -rf "$APP" "$BIN/echo-app" "$DESK/echo-app.desktop" "$ICONS/echo-app.png" "${XDG_CONFIG_HOME:-$HOME/.config}/autostart/echo-app.desktop"
  echo "Echo was removed. Your cards are kept in ~/.local/share/echo."
  exit 0
fi

echo "Installing Echo…"
rm -rf "$APP"; mkdir -p "$APP" "$BIN" "$DESK" "$ICONS"
LINE=$(awk '/^__ARCHIVE__$/ { print NR + 1; exit 0 }' "$0")
tail -n +"$LINE" "$0" | tar -xz -C "$APP"
ln -sf "$APP/Echo/Echo" "$BIN/echo-app"
cp "$APP/Echo/icon.png" "$ICONS/echo-app.png" 2>/dev/null || true
cat > "$DESK/echo-app.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Echo
Comment=Say it, keep it — voice flashcards
Exec=$APP/Echo/Echo
Icon=echo-app
Terminal=false
Categories=Education;Utility;
EOF
update-desktop-database "$DESK" >/dev/null 2>&1 || true
echo "Done. Open Echo from your app menu, or run: echo-app"
exit 0
__ARCHIVE__
