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
# possono essere lenti. Chromium non viene mai aperto prima che la
# salute locale risponda, altrimenti puo' restare su una pagina bianca
# anche quando il backend torna disponibile.
health_ok() {
  curl -fsS --max-time 2 http://127.0.0.1:8766/api/health >/dev/null 2>&1
}

wait_health() {
  waited=0
  while ! health_ok; do
    if [ "$MANUAL" -eq 0 ] && ! autostart_enabled; then
      log "Avvio automatico spento in Configurazione: smetto di aspettare il backend."
      return 1
    fi
    if [ "$waited" -eq 15 ] || { [ "$waited" -gt 15 ] && [ $((waited % 30)) -eq 0 ]; }; then
      log "Backend locale non risponde dopo ${waited} secondi: riavvio lariowall.service e continuo ad aspettare."
      systemctl --user restart lariowall.service 2>/dev/null || true
    fi
    sleep 1
    waited=$((waited + 1))
  done
  if [ "$waited" -gt 0 ]; then
    log "Backend locale pronto dopo ${waited} secondi."
  fi
  return 0
}

# Mentre Chromium e' aperto, un backend che cade puo' lasciare una
# pagina bianca senza far uscire Chromium. Dopo tre controlli falliti
# riavviamo il servizio; se non torna entro un minuto chiudiamo e
# rilanciamo Chromium, come farebbe Alt+F4 a mano.
run_kiosk_with_watchdog() {
  bash scripts/kiosk.sh &
  kiosk_pid=$!
  failures=0
  while kill -0 "$kiosk_pid" 2>/dev/null; do
    sleep 10
    if [ -f "$FLAG" ]; then
      break
    fi
    if health_ok; then
      failures=0
      continue
    fi
    failures=$((failures + 1))
    log "Controllo salute backend fallito (${failures}/3) con Chromium aperto."
    if [ "$failures" -ge 3 ]; then
      log "Backend non risponde con Chromium aperto: riavvio lariowall.service."
      systemctl --user restart lariowall.service 2>/dev/null || true
      recovered=0
      waited=0
      while [ "$waited" -lt 60 ]; do
        if health_ok; then
          recovered=1
          break
        fi
        sleep 2
        waited=$((waited + 2))
      done
      if [ "$recovered" -eq 1 ]; then
        log "Backend recuperato senza chiudere Chromium."
        failures=0
        continue
      fi
      log "Backend ancora muto: chiudo Chromium per rilanciarlo pulito."
      kill "$kiosk_pid" 2>/dev/null || true
      sleep 2
      kill -9 "$kiosk_pid" 2>/dev/null || true
      break
    fi
  done
  wait "$kiosk_pid" 2>/dev/null
  return $?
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

  if ! wait_health; then
    exit 0
  fi
  log "Avvio Chromium kiosk."
  run_kiosk_with_watchdog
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
