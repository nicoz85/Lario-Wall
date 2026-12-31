#!/bin/sh
# Supervisore leggero di Lario-Wall.
#
# Senza argomenti viene lanciato dal file XDG di autostart al login sul
# desktop e rispetta l'interruttore "Avvio automatico" in Configurazione
# (startup.autostart in config.json, attivo di default).
# Con --manual viene lanciato dal collegamento sul desktop: apre la
# dashboard una volta anche se l'avvio automatico e' spento.
#
# Se Chromium cade lo rilancia, con un tetto anti-loop. Se l'uscita e'
# intenzionale ("Esci al desktop") resta sul desktop.
cd "$(dirname "$0")/.." || exit 1
DIR="$(pwd)"
MANUAL=0
[ "$1" = "--manual" ] && MANUAL=1
mkdir -p data "$HOME/.local/state"
LOG="$HOME/.local/state/lariowall-autostart.log"
FLAG="$DIR/data/.uscita-intenzionale"

log() {
  printf '%s %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$1" >> "$LOG" 2>/dev/null || true
}

autostart_enabled() {
  python3 - <<'PY'
import json, sys
try:
    with open("config.json", encoding="utf-8") as f:
        cfg = json.load(f)
    enabled = cfg.get("startup", {}).get("autostart", True)
except Exception:
    enabled = True
sys.exit(0 if enabled is True else 1)
PY
}

if [ "$MANUAL" -eq 0 ] && ! autostart_enabled; then
  log "Avvio automatico spento in Configurazione: resto sul desktop."
  exit 0
fi

# Un solo supervisore alla volta. Se flock non c'e', si prosegue comunque:
# il profilo Chromium dedicato impedisce una seconda finestra kiosk.
if command -v flock >/dev/null 2>&1; then
  exec 9>"$DIR/data/autostart.lock"
  if ! flock -n 9; then
    log "Supervisore gia' attivo: esco."
    exit 0
  fi
fi

# Un flag rimasto da una sessione precedente non deve bloccare questo avvio.
rm -f "$FLAG"

if command -v xset >/dev/null 2>&1; then
  xset s off -dpms 2>/dev/null || true
fi

# Aspetta il backend locale: dopo un salto di corrente rete e servizio
# possono essere lenti. La pagina e' locale, quindi non serve internet.
wait_health() {
  i=0
  restarted=0
  while [ "$i" -lt 60 ]; do
    if curl -s --max-time 2 http://127.0.0.1:8766/api/health >/dev/null 2>&1; then
      return 0
    fi
    if [ "$i" -eq 15 ] && [ "$restarted" -eq 0 ]; then
      systemctl --user restart lariowall.service 2>/dev/null || true
      restarted=1
    fi
    i=$((i + 1))
    sleep 1
  done
  log "Backend locale non risponde dopo 60 secondi: provo comunque ad aprire Chromium."
  return 1
}

attempts=""
while :; do
  if [ "$MANUAL" -eq 0 ] && ! autostart_enabled; then
    log "Avvio automatico spento in Configurazione: non rilancio Chromium."
    exit 0
  fi

  now="$(date +%s)"
  kept=""
  count=0
  for t in $attempts; do
    if [ $((now - t)) -lt 600 ]; then
      kept="$kept $t"
      count=$((count + 1))
    fi
  done
  attempts="$kept"
  if [ "$count" -ge 5 ]; then
    log "Chromium e' uscito 5 volte in 10 minuti: mi fermo e lascio il desktop."
    exit 1
  fi
  attempts="$attempts $now"

  wait_health || true
  log "Avvio Chromium kiosk."
  bash scripts/kiosk.sh
  status=$?
  log "Chromium uscito con codice $status."

  if [ -f "$FLAG" ]; then
    rm -f "$FLAG"
    log "Uscita intenzionale: resto sul desktop."
    exit 0
  fi
  if [ "$MANUAL" -eq 0 ] && ! autostart_enabled; then
    log "Avvio automatico spento in Configurazione: resto sul desktop."
    exit 0
  fi
  sleep 5
done
