#!/bin/sh
set -e
cd "$(dirname "$0")/.." || exit 1
DIR="$(pwd)"
chmod +x scripts/*.sh
# The publication channel does not preserve executable bits: never rely on them.
# Ignore mode-only changes so future updates are not blocked after chmod.
if [ -d .git ]; then git config core.fileMode false || true; fi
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
# Avvio automatico grafico: segue l'interruttore in Configurazione
# (startup.autostart in config.json, attivo di default). Se e' spento,
# installazione e aggiornamenti rimuovono il file e non lo ricreano.
mkdir -p "$HOME/.config/autostart"
if python3 - <<'PY'
import json, sys
try:
    with open("config.json", encoding="utf-8") as f:
        cfg = json.load(f)
    enabled = cfg.get("startup", {}).get("autostart", True)
except Exception:
    enabled = True
sys.exit(0 if enabled is True else 1)
PY
then
  cat > "$HOME/.config/autostart/lariowall.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Lario-Wall
Comment=Avvia la dashboard Lario-Wall a tutto schermo
Exec=/bin/bash $DIR/scripts/autostart.sh
Icon=video-display
Terminal=false
Categories=Utility;
X-GNOME-Autostart-Delay=5
EOF
  chmod +x "$HOME/.config/autostart/lariowall.desktop" || true
  echo "Avvio automatico acceso: Lario-Wall partira' al login sul desktop."
else
  rm -f "$HOME/.config/autostart/lariowall.desktop"
  echo "Avvio automatico spento in Configurazione: al login restera' il desktop."
fi
bash scripts/shortcuts.sh
# Keep the screen on while kiosk runs (night dim/standby are handled in the page).
if command -v xset >/dev/null 2>&1; then xset s off -dpms 2>/dev/null || true; fi
echo "Installato. Servizio: systemctl --user status lariowall"
echo "Dashboard: collegamento Lario-Wall sul desktop; avvio automatico regolabile in Configurazione."
