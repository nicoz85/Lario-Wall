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
# Never open Chromium before the local backend answers: opening on a
# dead backend can leave a permanent white page. Restart the service
# periodically and keep waiting on the desktop instead.
waited=0
while ! curl -fsS --max-time 2 http://127.0.0.1:8766/api/health >/dev/null 2>&1; do
  if [ "$waited" -eq 10 ] || { [ "$waited" -gt 10 ] && [ $((waited % 30)) -eq 0 ]; }; then
    systemctl --user restart lariowall.service 2>/dev/null || true
  fi
  sleep 1
  waited=$((waited + 1))
done
exec "$CHROME" --kiosk --noerrdialogs --disable-infobars --no-first-run \
  --password-store=basic \
  --disable-session-crashed-bubble --user-data-dir="$PROFILE" \
  http://127.0.0.1:8766/
