#!/bin/sh
# Dedicated profile: fullscreen even if another Chromium window is open.
PROFILE="$HOME/.config/lariowall-chromium"
mkdir -p "$PROFILE"
for bin in chromium chromium-browser google-chrome; do
  if command -v "$bin" >/dev/null 2>&1; then CHROME="$bin"; break; fi
done
if [ -z "$CHROME" ]; then echo "Chromium non trovato: vedi INSTALLAZIONE.txt"; exit 1; fi
exec "$CHROME" --kiosk --noerrdialogs --disable-infobars --no-first-run \
  --disable-session-crashed-bubble --user-data-dir="$PROFILE" \
  http://127.0.0.1:8766/
