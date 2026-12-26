#!/bin/sh
set -e
cd "$(dirname "$0")/.." || exit 1
# Local config.json and data/ are gitignored and preserved.
git config core.fileMode false
git pull --ff-only
chmod +x scripts/*.sh || true
systemctl --user restart lariowall.service || true
echo "Aggiornato a $(git rev-parse --short HEAD)"
