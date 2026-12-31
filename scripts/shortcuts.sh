#!/bin/sh
# (Re)create desktop shortcuts and mark them trusted/executable.
# Raspberry Pi OS may show .desktop files as untrusted text otherwise.
cd "$(dirname "$0")/.." || exit 1
DIR="$(pwd)"
DESKTOP_DIR="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
mkdir -p "$DESKTOP_DIR"
cat > "$DESKTOP_DIR/Lario-Wall.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Lario-Wall
Comment=Apri la dashboard Lario-Wall a tutto schermo
Exec=/bin/bash $DIR/scripts/autostart.sh --manual
Icon=video-display
Terminal=false
Categories=Utility;
EOF
cat > "$DESKTOP_DIR/Aggiorna-Lario-Wall.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Aggiorna Lario-Wall
Comment=Scarica l'ultima versione da GitHub e riapri la dashboard
Exec=/bin/bash $DIR/scripts/update-desktop.sh
Icon=system-software-update
Terminal=true
Categories=Utility;
EOF
chmod +x "$DESKTOP_DIR/Lario-Wall.desktop" "$DESKTOP_DIR/Aggiorna-Lario-Wall.desktop"
if command -v gio >/dev/null 2>&1; then
  gio set "$DESKTOP_DIR/Lario-Wall.desktop" metadata::trusted true 2>/dev/null || true
  gio set "$DESKTOP_DIR/Aggiorna-Lario-Wall.desktop" metadata::trusted true 2>/dev/null || true
fi
echo "Collegamenti desktop ricreati in $DESKTOP_DIR"
