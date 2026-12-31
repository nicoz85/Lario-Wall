"""Avvio automatico grafico di Lario-Wall.

L'interruttore vive in config.json (startup.autostart). Quando e' attivo
esiste un file XDG in ~/.config/autostart che al login sul desktop lancia
il supervisore scripts/autostart.sh; quando e' spento il file viene
rimosso, cosi' installazione e aggiornamenti non lo ricreano.
"""
import os

from .config import ROOT

AUTOSTART_FILENAME = "lariowall.desktop"
EXIT_FLAG = os.path.join("data", ".uscita-intenzionale")


def autostart_path(home=None):
    home = home or os.path.expanduser("~")
    return os.path.join(home, ".config", "autostart", AUTOSTART_FILENAME)


def desktop_entry(root=ROOT):
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Lario-Wall\n"
        "Comment=Avvia la dashboard Lario-Wall a tutto schermo\n"
        "Exec=/bin/bash %s/scripts/autostart.sh\n"
        "Icon=video-display\n"
        "Terminal=false\n"
        "Categories=Utility;\n"
        "X-GNOME-Autostart-Delay=5\n"
    ) % root


def sync_autostart(enabled, root=ROOT, home=None):
    """Crea/ripara o rimuove il file XDG secondo l'interruttore."""
    path = autostart_path(home)
    if enabled:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(desktop_entry(root))
        os.replace(tmp, path)
        try:
            os.chmod(path, 0o755)
        except OSError:
            pass
        return {"enabled": True, "file_present": True, "path": path}
    try:
        os.remove(path)
    except FileNotFoundError:
        pass
    return {"enabled": False, "file_present": False, "path": path}


def autostart_status(cfg, home=None):
    enabled = bool(cfg.get("startup", {}).get("autostart", True))
    return {"autostart": enabled,
            "autostart_file_present": os.path.isfile(autostart_path(home))}


def mark_intentional_exit(root=ROOT):
    """Segnala al supervisore che l'uscita e' voluta: non rilanciare."""
    path = os.path.join(root, EXIT_FLAG)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("uscita intenzionale\n")
    return path
