#!/bin/sh
set -e
cd "$(dirname "$0")/.." || exit 1
DIR="$(pwd)"
chmod +x scripts/*.sh
mkdir -p data "$HOME/.config/systemd/user" "$HOME/Desktop"
if [ ! -f config.json ]; then cp config.example.json config.json; chmod 600 config.json; fi
cat > "$HOME/.config/systemd/user/lariowall.service" <<EOF
[Unit]
Description=Lario-Wall
After=network-online.target
[Service]
WorkingDirectory=$DIR
ExecStart=/usr/bin/python3 -m app.server
Restart=on-failure
RestartSec=5
[Install]
WantedBy=default.target
EOF
systemctl --user daemon-reload
systemctl --user enable --now lariowall.service
# Desktop shortcuts
cat > "$HOME/Desktop/Lario-Wall.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Lario-Wall
Exec=$DIR/scripts/kiosk.sh
Terminal=false
Categories=Utility;
EOF
cat > "$HOME/Desktop/Aggiorna-Lario-Wall.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Aggiorna Lario-Wall
Exec=$DIR/scripts/update-desktop.sh
Terminal=true
Categories=Utility;
EOF
chmod +x "$HOME/Desktop/Lario-Wall.desktop" "$HOME/Desktop/Aggiorna-Lario-Wall.desktop"
# Keep the screen on while kiosk runs (night dim/standby are handled in the page).
if command -v xset >/dev/null 2>&1; then xset s off -dpms 2>/dev/null || true; fi
echo "Installato. Servizio: systemctl --user status lariowall"
echo "Apri la dashboard dal collegamento Lario-Wall sul desktop."
