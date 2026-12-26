#!/usr/bin/env python3
"""Save a secret into local config.json with hidden input. Never prints the value.
Usage: python3 scripts/set-secret.py tomtom   (or: pihole)"""
import getpass, json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
path = os.path.join(ROOT, "config.json")
cfg = {}
if os.path.exists(path):
    cfg = json.load(open(path, encoding="utf-8"))
what = sys.argv[1] if len(sys.argv) > 1 else ""
if what == "tomtom":
    key = getpass.getpass("Chiave TomTom (non si vede mentre scrivi): ").strip()
    if not key: sys.exit("Nessuna chiave inserita, non salvo niente.")
    cfg.setdefault("tomtom", {})["api_key"] = key
elif what == "pihole":
    host = input("Indirizzo Pi-hole, per esempio 192.168.1.10: ").strip()
    password = getpass.getpass("Password applicativa Pi-hole (non si vede): ").strip()
    if not host or not password: sys.exit("Dati mancanti, non salvo niente.")
    cfg.setdefault("pihole", {}).update({"host": host, "app_password": password})
else:
    sys.exit("Uso: python3 scripts/set-secret.py tomtom   oppure   pihole")
json.dump(cfg, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
os.chmod(path, 0o600)
print("Salvato solo su questo Raspberry, in config.json. Ora attiva il modulo dalla pagina di configurazione.")
