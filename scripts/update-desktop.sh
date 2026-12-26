#!/bin/sh
cd "$(dirname "$0")/.." || exit 1
./scripts/update.sh
echo "Premi Invio per chiudere e riaprire la dashboard."
read dummy
./scripts/kiosk.sh
