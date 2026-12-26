#!/bin/sh
# Dedicated profile: fullscreen even if another Chromium window is open.
PROFILE="$HOME/.config/lariowall-chromium"
mkdir -p "$PROFILE"
for bin in chromium chromium-browser google-chrome; do
  if command -v "$bin" >/dev/null 2>&1; then CHROME="$bin"; break; fi
done
if [ -z "$CHROME" ]; then echo "Chromium non trovato: vedi INSTALLAZIONE.txt"; exit 1; fi
# --password-store=basic: niente prompt del portachiavi GNOME al primo avvio.
# If a previous kiosk died badly, stale singleton locks can make
# Chromium exit instantly with no window. Clear them only when no
# Chromium with our profile is actually running.
if ! pgrep -f "lariowall-chromium" >/dev/null 2>&1; then
  rm -f "$PROFILE/SingletonLock" "$PROFILE/SingletonCookie" "$PROFILE/SingletonSocket"
fi
# Wait briefly for the local service so we never open on an error page.
for i in 1 2 3 4 5 6 7 8 9 10; do
  if curl -s --max-time 2 http://127.0.0.1:8766/api/health >/dev/null 2>&1; then break; fi
  systemctl --user restart lariowall.service 2>/dev/null || true
  sleep 1
done
exec "$CHROME" --kiosk --noerrdialogs --disable-infobars --no-first-run \
  --password-store=basic \
  --disable-session-crashed-bubble --user-data-dir="$PROFILE" \
  http://127.0.0.1:8766/
