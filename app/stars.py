"""Pagina Stelle: mappa circolare del cielo sopra Como, ora.

Calcolo tutto locale: coordinate equatoriali del catalogo compatto
(app/star_catalog.py) convertite in altezza/azimut per Como e
proiettate sul cerchio dell'orizzonte. Convenzione della mappa
celeste guardando in alto: nord in alto, sud in basso, EST A
SINISTRA e OVEST A DESTRA (come quando si alza la testa verso il
cielo, al contrario di una carta geografica).

Le coordinate di disegno sono in un riquadro 400x400: le calcola
il backend, cosi' frontend, test e anteprima usano gli stessi
numeri e le etichette non si sovrappongono.
"""
from __future__ import annotations

import math
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from . import sky
from .star_catalog import CONSTELLATIONS, STARS

VIEW = 400.0          # lato del riquadro di disegno (SVG viewBox)
CENTER = VIEW / 2
RADIUS = 186.0        # cerchio dell'orizzonte; spazio per N/E/S/O
MAX_LABELS = 13       # oltre, sul 7 pollici diventa illeggibile
LABEL_MIN_ALT = 14.0  # etichette solo ben sopra l'orizzonte
DIRS = sky.DIRS


def project(alt_deg, az_deg):
    """Altezza/azimut -> punto sul cerchio (E sinistra, O destra)."""
    r = max(0.0, (90.0 - alt_deg) / 90.0) * RADIUS
    az = math.radians(az_deg)
    return (CENTER - r * math.sin(az), CENTER - r * math.cos(az))


def _star_radius(mag):
    return round(min(4.2, max(0.8, 3.1 - 0.55 * mag)), 2)


def _label_box(x, y, text):
    """Rettangolo stimato dell'etichetta (testo centrato, 13 px)."""
    half_w = len(text) * 3.9 + 4
    return (x - half_w, y - 9, x + half_w, y + 9)


def _overlaps(a, b, pad=5.0):
    return not (a[2] + pad < b[0] or b[2] + pad < a[0]
                or a[3] + pad < b[1] or b[3] + pad < a[1])


def star_map(now=None, tz_name="Europe/Rome"):
    """Mappa pronta da disegnare per l'istante dato (default: ora)."""
    tz = ZoneInfo(tz_name)
    now_local = now or datetime.now(tz)
    if now_local.tzinfo is None:
        now_local = now_local.replace(tzinfo=tz)
    now_utc = now_local.astimezone(timezone.utc)

    positions = {}   # nome stella -> dict con alt/az/x/y
    stars_out = []
    for name, ra_h, dec, mag, key in STARS:
        alt, az = sky.altaz(ra_h * 15.0, dec, now_utc)
        x, y = project(alt, az)
        positions[name] = {"alt": alt, "az": az, "x": x, "y": y,
                           "mag": mag, "key": key}
        if alt >= -1.0:
            stars_out.append({
                "name": name, "x": round(x, 1), "y": round(y, 1),
                "r": _star_radius(mag),
                "opacity": round(min(1.0, max(0.35, 1.05 - 0.16 * mag)), 2),
                "altitude_deg": round(alt), "azimuth_deg": round(az),
            })
    stars_out.sort(key=lambda s: -s["r"])

    lines_out = []
    for key, (_label, _prom, pairs) in CONSTELLATIONS.items():
        for a, b in pairs:
            pa, pb = positions[a], positions[b]
            if pa["alt"] >= 0 and pb["alt"] >= 0:
                lines_out.append([round(pa["x"], 1), round(pa["y"], 1),
                                  round(pb["x"], 1), round(pb["y"], 1)])

    # Centroide (stelle brillanti sopra l'orizzonte) per etichetta
    # e per la classifica "meglio visibili adesso".
    constellations = []
    for key, (label, prominence, _pairs) in CONSTELLATIONS.items():
        members = [p for p in positions.values()
                   if p["key"] == key and p["alt"] > 5 and p["mag"] <= 3.6]
        if len(members) < 2:
            continue
        cx = sum(p["x"] for p in members) / len(members)
        cy = sum(p["y"] for p in members) / len(members)
        mean_alt = sum(p["alt"] for p in members) / len(members)
        # Azimut medio circolare dei membri.
        sx = sum(math.sin(math.radians(p["az"])) for p in members)
        sy = sum(math.cos(math.radians(p["az"])) for p in members)
        mean_az = math.degrees(math.atan2(sx, sy)) % 360
        constellations.append({
            "key": key, "name": label, "prominence": prominence,
            "x": cx, "y": cy, "mean_alt": mean_alt, "mean_az": mean_az,
            "visible_stars": len(members),
        })

    labels_out, placed = [], []
    for c in sorted(constellations,
                    key=lambda c: (c["prominence"], -c["mean_alt"])):
        if len(labels_out) >= MAX_LABELS:
            break
        if c["prominence"] > 23 or c["mean_alt"] < LABEL_MIN_ALT:
            continue
        # Prima il centroide, poi piccoli spostamenti: meglio un
        # nome un po' decentrato che una costellazione senza nome.
        for dx, dy in ((0, 0), (0, -20), (0, 20), (-26, 0), (26, 0),
                       (-20, -16), (20, 16)):
            lx, ly = c["x"] + dx, c["y"] + dy
            box = _label_box(lx, ly, c["name"])
            if (box[0] < 4 or box[2] > VIEW - 4
                    or box[1] < 4 or box[3] > VIEW - 4):
                continue
            if any(_overlaps(box, other) for other in placed):
                continue
            placed.append(box)
            labels_out.append({"name": c["name"], "x": round(lx, 1),
                               "y": round(ly, 1)})
            break

    best = []
    for c in sorted(constellations, key=lambda c: -c["mean_alt"]):
        if c["mean_alt"] < 18 or c["visible_stars"] < 3:
            continue
        direction = DIRS[int((c["mean_az"] + 22.5) // 45) % 8]
        if c["mean_alt"] >= 72:
            where = "quasi allo zenit, sopra la testa"
        elif c["mean_alt"] >= 40:
            where = f"a {direction}, alto nel cielo"
        else:
            where = f"a {direction}"
        best.append({
            "name": c["name"],
            "direction": direction,
            "where": where,
            "altitude_deg": round(c["mean_alt"]),
        })
        if len(best) >= 4:
            break

    # Luna e pianeti: solo se sopra l'orizzonte, senza affollare.
    bodies = []
    m = sky.moon(now_utc)
    moon_alt, moon_az = sky.altaz(m["_ra"], m["_dec"], now_utc)
    moon_info = {"phase": m["phase"],
                 "illumination_percent": m["illumination_percent"],
                 "above_horizon": moon_alt > 0,
                 "direction": DIRS[int((moon_az + 22.5) // 45) % 8]}
    if moon_alt > 2:
        x, y = project(moon_alt, moon_az)
        bodies.append({"name": "Luna", "kind": "luna",
                       "x": round(x, 1), "y": round(y, 1),
                       "altitude_deg": round(moon_alt)})
    # Pianeti solo col cielo abbastanza scuro: di giorno sarebbero
    # in posizione ma invisibili, e la mappa non deve prometterli.
    sun_alt_early = sky.sun_altitude(now_utc)
    for p in sky.planet_positions(now_utc):
        if p["altitude_deg"] > 3 and sun_alt_early <= -6:
            x, y = project(p["altitude_deg"], p["azimuth_deg"])
            bodies.append({"name": p["name"], "kind": "pianeta",
                           "x": round(x, 1), "y": round(y, 1),
                           "altitude_deg": round(p["altitude_deg"])})
    # Etichette dei corpi: di lato al punto; se due corpi sono
    # vicini (es. Luna e un pianeta), la seconda scende sotto,
    # cosi' i nomi non si coprono.
    body_boxes = []
    for body in bodies:
        lx = min(VIEW - 44, body["x"] + 10)
        ly = max(14, body["y"] - 8)
        box = (lx, ly - 9, lx + len(body["name"]) * 7.8 + 4, ly + 9)
        while any(_overlaps(box, other, pad=2.0) for other in body_boxes):
            ly += 18
            box = (lx, ly - 9, lx + len(body["name"]) * 7.8 + 4, ly + 9)
        body_boxes.append(box)
        body["label_x"] = round(lx, 1)
        body["label_y"] = round(ly, 1)

    sun_alt = sky.sun_altitude(now_utc)
    if sun_alt > -1:
        light_note = ("È ancora chiaro: la mappa mostra già le "
                      "costellazioni in posizione, ma le stelle si "
                      "vedranno dopo il tramonto.")
    elif sun_alt > -12:
        light_note = ("Crepuscolo: le stelle più brillanti stanno "
                      "comparendo.")
    else:
        light_note = "Buio: è il momento migliore per guardare in su."

    return {
        "available": True,
        "place": "Como",
        "generated_at": now_local.isoformat(),
        "date_label": now_local.strftime("%d/%m/%Y"),
        "time_label": now_local.strftime("%H:%M"),
        "sun_altitude_deg": round(sun_alt, 1),
        "light_note": light_note,
        "stars": stars_out,
        "lines": lines_out,
        "labels": labels_out,
        "best": best,
        "bodies": bodies,
        "moon": moon_info,
        "cardinals": {"nord": [CENTER, CENTER - RADIUS - 8],
                      "sud": [CENTER, CENTER + RADIUS + 16],
                      "est": [CENTER - RADIUS - 8, CENTER + 5],
                      "ovest": [CENTER + RADIUS + 8, CENTER + 5]},
        "source": ("Calcolo locale per Como · stelle brillanti J2000, "
                   "selezione manuale · linee tradizionali"),
    }


class StarsService:
    """Wrapper con errore in parole semplici, come le altre fonti."""

    def __init__(self, config):
        self.config = config

    def stars(self, now=None):
        try:
            return star_map(now, self.config.get("timezone",
                                                 "Europe/Rome"))
        except Exception:
            return {"available": False,
                    "message": "Mappa delle stelle non disponibile ora. "
                               "Riprovo da solo tra pochi minuti."}
