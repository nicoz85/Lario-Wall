#!/bin/sh
# (Re)create desktop shortcuts and mark them trusted/executable.
# Raspberry Pi OS may show .desktop files as untrusted text otherwise.
cd "$(dirname "$0")/.." || exit 1
DIR="$(pwd)"
mkdir -p "$HOME/Desktop"
cat > "$HOME/Desktop/Lario-Wall.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Lario-Wall
Comment=Apri la dashboard Lario-Wall a tutto schermo
Exec=/bin/bash $DIR/scripts/kiosk.sh
Icon=video-display
Terminal=false
Categories=Utility;
EOF
cat > "$HOME/Desktop/Aggiorna-Lario-Wall.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Aggiorna Lario-Wall
Comment=Scarica l'ultima versione da GitHub e riapri la dashboard
Exec=/bin/bash $DIR/scripts/update-desktop.sh
Icon=system-software-update
Terminal=true
Categories=Utility;
EOF
chmod +x "$HOME/Desktop/Lario-Wall.desktop" "$HOME/Desktop/Aggiorna-Lario-Wall.desktop"
if command -v gio >/dev/null 2>&1; then
  gio set "$HOME/Desktop/Lario-Wall.desktop" metadata::trusted true 2>/dev/null || true
  gio set "$HOME/Desktop/Aggiorna-Lario-Wall.desktop" metadata::trusted true 2>/dev/null || true
fi
echo "Collegamenti desktop ricreati in $HOME/Desktop"
