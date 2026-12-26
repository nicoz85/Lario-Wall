#!/bin/sh
cd "$(dirname "$0")/.." || exit 1
bash scripts/update.sh
echo "Premi Invio per chiudere e riaprire la dashboard."
read dummy
bash scripts/kiosk.sh
