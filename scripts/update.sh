#!/bin/sh
set -e
cd "$(dirname "$0")/.." || exit 1
# Local config.json and data/ are gitignored and preserved.
git config core.fileMode false
git pull --ff-only
chmod +x scripts/*.sh || true
# Refresh service + desktop shortcuts on every update, so a broken or
# untrusted .desktop file heals itself instead of stranding the user.
bash scripts/install.sh >/dev/null 2>&1 || true
systemctl --user restart lariowall.service || true
echo "Aggiornato a $(git rev-parse --short HEAD)"
