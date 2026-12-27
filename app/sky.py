"""Cielo di stasera: Luna, pianeti, sciami e ISS.

Luna/pianeti/sciami calcolati in locale (formule semplificate,
precisione indicativa da dashboard). ISS da dati orbitali TLE
gratuiti CelesTrak, senza chiave, cache lunga.
Coordinate: Como (centro), mai coordinate precise di casa.
"""
from __future__ import annotations

import math
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

LAT, LON = 45.8081, 9.0852  # Como
TLE_URL = ("https://celestrak.org/NORAD/elements/gp.php"
           "?CATNR=25544&FORMAT=TLE")
SHOWERS = [("Quadrantidi", 1, 3), ("Liridi", 4, 22),
           ("Eta Aquaridi", 5, 6), ("Perseidi", 8, 12),
           ("Orionidi", 10, 21), ("Leonidi", 11, 17),
           ("Geminidi", 12, 14), ("Ursidi", 12, 22)]
DIRS = ["nord", "nord-est", "est", "sud-est",
        "sud", "sud-ovest", "ovest", "nord-ovest"]


def _jd(dt):
    return dt.timestamp() / 86400.0 + 2440587.5


def _sun_ecliptic_lon(dt):
    n = _jd(dt) - 2451545.0
    L = (280.460 + 0.9856474 * n) % 360
    g = math.radians((357.528 + 0.9856003 * n) % 360)
    return (L + 1.915 * math.sin(g) + 0.020 * math.sin(2 * g)) % 360


def _radec(ecl_lon_deg, ecl_lat_deg=0.0):
    eps = math.radians(23.439)
    lon, lat = math.radians(ecl_lon_deg), math.radians(ecl_lat_deg)
    ra = math.atan2(math.sin(lon) * math.cos(eps)
                    - math.tan(lat) * math.sin(eps), math.cos(lon))
    dec = math.asin(math.sin(lat) * math.cos(eps)
                    + math.cos(lat) * math.sin(eps) * math.sin(lon))
    return math.degrees(ra) % 360, math.degrees(dec)


def _altaz(ra_deg, dec_deg, dt):
    # Tempo siderale approssimato (GMST).
    jd = _jd(dt)
    gmst = (280.46061837 + 360.98564736629 * (jd - 2451545.0)) % 360
    lst = gmst + LON
    ha = math.radians((lst - ra_deg + 540) % 360 - 180)
    dec, lat = math.radians(dec_deg), math.radians(LAT)
    alt = math.asin(math.sin(dec) * math.sin(lat)
                    + math.cos(dec) * math.cos(lat) * math.cos(ha))
    az = math.atan2(math.sin(ha),
                    math.cos(ha) * math.sin(lat)
                    - math.tan(dec) * math.cos(lat))
    return math.degrees(alt), (math.degrees(az) + 180) % 360


def altaz(ra_deg, dec_deg, dt):
    """Altezza e azimut (gradi) da Como per coordinate equatoriali.

    Azimut: 0 = nord, 90 = est, 180 = sud, 270 = ovest.
    Usata anche dalla pagina Stelle (app/stars.py).
    """
    return _altaz(ra_deg, dec_deg, dt)


def sun_altitude(dt):
    ra, dec = _radec(_sun_ecliptic_lon(dt))
    return _altaz(ra, dec, dt)[0]


def moon(dt):
    """Fase, illuminazione e posizione approssimata della Luna."""
    age = ((_jd(dt) - 2451550.1) % 29.530588853)
    frac = age / 29.530588853
    illum = round((1 - math.cos(2 * math.pi * frac)) / 2 * 100)
    names = ["Luna nuova", "Falce crescente", "Primo quarto",
             "Gibbosa crescente", "Luna piena", "Gibbosa calante",
             "Ultimo quarto", "Falce calante"]
    name = names[int((frac * 8 + 0.5)) % 8]
    # Longitudine eclittica approssimata della Luna.
    n = _jd(dt) - 2451545.0
    lon = (218.316 + 13.176396 * n) % 360
    lat_ecl = 5.128 * math.sin(math.radians((93.272 + 13.065993 * n) % 360))
    ra, dec = _radec(lon, lat_ecl)
    return {"phase": name, "illumination_percent": illum,
            "age_days": round(age, 1), "fraction": round(frac, 3),
            "_ra": ra, "_dec": dec}


def _crossing_times(ra, dec, day_start_utc):
    """Sorgere/calar approssimati: scansione altitudine ogni 10 minuti."""
    rise = sett = None
    prev_t, prev_alt = None, None
    for i in range(0, 24 * 6 + 1):
        t = day_start_utc + timedelta(minutes=10 * i)
        alt = _altaz(ra, dec, t)[0]
        if prev_alt is not None:
            if prev_alt < 0 <= alt and rise is None:
                rise = t
            if prev_alt >= 0 > alt and sett is None:
                sett = t
        prev_t, prev_alt = t, alt
    return rise, sett


# Elementi orbitali approssimati (JPL): a[UA], e, I, L, ϖ, Ω + tassi/sec.
_PLANETS = {
    "Mercurio": (0.38709927, 0.20563593, 7.00497902, 252.25032350,
                 77.45779628, 48.33076593),
    "Venere": (0.72333566, 0.00677672, 3.39467605, 181.97909950,
               131.60246718, 76.67984255),
    "Marte": (1.52371034, 0.09339410, 1.84969142, 355.45343283,
              336.05637041, 49.55953891),
    "Giove": (5.20288700, 0.04838624, 1.30439695, 34.39644051,
              14.72847983, 100.47390909),
    "Saturno": (9.53667594, 0.05386179, 2.48599187, 49.95424423,
                92.59887831, 113.66242448),
}
_RATES = {  # variazione longitudine media, gradi/secolo
    "Mercurio": 149472.67411175, "Venere": 58517.81538729,
    "Marte": 19140.30268499, "Giove": 3034.74612775,
    "Saturno": 1222.49362201,
}


def _planet_xyz(name, dt):
    a, e, inc, L, varpi, node = _PLANETS[name]
    T = (_jd(dt) - 2451545.0) / 36525.0
    L = (L + _RATES[name] * T) % 360
    M = math.radians((L - varpi) % 360)
    E = M + e * math.sin(M)
    for _ in range(5):
        E = E - (E - e * math.sin(E) - M) / (1 - e * math.cos(E))
    xp = a * (math.cos(E) - e)
    yp = a * math.sqrt(1 - e * e) * math.sin(E)
    w = math.radians(varpi - node)
    node_r, inc_r = math.radians(node), math.radians(inc)
    cw, sw, cn, sn, ci, si = (math.cos(w), math.sin(w), math.cos(node_r),
                              math.sin(node_r), math.cos(inc_r),
                              math.sin(inc_r))
    x = (cw * cn - sw * sn * ci) * xp + (-sw * cn - cw * sn * ci) * yp
    y = (cw * sn + sw * cn * ci) * xp + (-sw * sn + cw * cn * ci) * yp
    z = (sw * si) * xp + (cw * si) * yp
    return x, y, z


def planet_positions(dt):
    """Posizioni approssimate di tutti i pianeti visibili a occhio.

    Ritorna nome, ascensione retta/declinazione (gradi) e
    altezza/azimut da Como, anche sotto l'orizzonte: decide chi
    chiama cosa mostrare (pagina Cielo e pagina Stelle).
    """
    sun_lon = math.radians(_sun_ecliptic_lon(dt))
    # Terra eliocentrica approssimata (orbita circolare, 1 UA).
    ex, ey = -math.cos(sun_lon), -math.sin(sun_lon)
    out = []
    for name in _PLANETS:
        x, y, z = _planet_xyz(name, dt)
        gx, gy, gz = x - ex, y - ey, z
        lon = math.degrees(math.atan2(gy, gx)) % 360
        lat_ecl = math.degrees(math.atan2(
            gz, math.hypot(gx, gy)))
        ra, dec = _radec(lon, lat_ecl)
        alt, az = _altaz(ra, dec, dt)
        out.append({"name": name, "ra_deg": ra, "dec_deg": dec,
                    "altitude_deg": alt, "azimuth_deg": az})
    return out


def planets(dt):
    """Pianeti sopra l'orizzonte all'istante dato (dopo il tramonto)."""
    sun_lon = math.radians(_sun_ecliptic_lon(dt))
    # Terra eliocentrica approssimata (orbita circolare, 1 UA).
    ex, ey = -math.cos(sun_lon), -math.sin(sun_lon)
    out = []
    for name in _PLANETS:
        x, y, z = _planet_xyz(name, dt)
        gx, gy, gz = x - ex, y - ey, z
        lon = math.degrees(math.atan2(gy, gx)) % 360
        lat_ecl = math.degrees(math.atan2(
            gz, math.hypot(gx, gy)))
        ra, dec = _radec(lon, lat_ecl)
        alt, az = _altaz(ra, dec, dt)
        if alt > 3:
            out.append({"name": name,
                        "direction": DIRS[int((az + 22.5) // 45) % 8],
                        "height": "alto" if alt > 30 else "basso",
                        "altitude_deg": round(alt)})
    return sorted(out, key=lambda p: -p["altitude_deg"])


def next_shower(today):
    best = None
    for year in (today.year, today.year + 1):
        for name, month, day in SHOWERS:
            from datetime import date
            peak = date(year, month, day)
            delta = (peak - today).days
            if delta >= 0 and (best is None or delta < best[2]):
                best = (name, peak, delta)
    name, peak, delta = best
    return {"name": name, "peak": peak.isoformat(), "days": delta}


# --- ISS da TLE -----------------------------------------------------------
def parse_tle(text):
    lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
    l1 = next(ln for ln in lines if ln.startswith("1 "))
    l2 = next(ln for ln in lines if ln.startswith("2 "))
    epoch_year = int(l1[18:20])
    epoch_year += 2000 if epoch_year < 57 else 1900
    epoch_day = float(l1[20:32])
    epoch = (datetime(epoch_year, 1, 1, tzinfo=timezone.utc)
             + timedelta(days=epoch_day - 1))
    return {"epoch": epoch,
            "inclination": float(l2[8:16]),
            "raan": float(l2[17:25]),
            "eccentricity": float("0." + l2[26:33].strip()),
            "arg_perigee": float(l2[34:42]),
            "mean_anomaly": float(l2[43:51]),
            "mean_motion": float(l2[52:63])}  # giri/giorno


def _iss_position(tle, dt):
    """Posizione ECI approssimata (Kepler + regressione nodale J2)."""
    mu, re = 398600.8, 6378.137
    n = tle["mean_motion"] * 2 * math.pi / 86400.0
    a = (mu / (n * n)) ** (1 / 3)
    e = tle["eccentricity"]
    inc = math.radians(tle["inclination"])
    dt_s = (dt - tle["epoch"]).total_seconds()
    j2 = 1.08262668e-3
    p = a * (1 - e * e)
    raan_dot = -1.5 * j2 * (re / p) ** 2 * n * math.cos(inc)
    argp_dot = 0.75 * j2 * (re / p) ** 2 * n * (5 * math.cos(inc) ** 2 - 1)
    raan = math.radians(tle["raan"]) + raan_dot * dt_s
    argp = math.radians(tle["arg_perigee"]) + argp_dot * dt_s
    M = math.radians(tle["mean_anomaly"]) + n * dt_s
    E = M
    for _ in range(6):
        E = E - (E - e * math.sin(E) - M) / (1 - e * math.cos(E))
    nu = math.atan2(math.sqrt(1 - e * e) * math.sin(E), math.cos(E) - e)
    r = a * (1 - e * math.cos(E))
    u = argp + nu
    x = r * (math.cos(raan) * math.cos(u)
             - math.sin(raan) * math.sin(u) * math.cos(inc))
    y = r * (math.sin(raan) * math.cos(u)
             + math.cos(raan) * math.sin(u) * math.cos(inc))
    z = r * (math.sin(u) * math.sin(inc))
    return x, y, z


def _iss_altaz(tle, dt):
    x, y, z = _iss_position(tle, dt)
    jd = _jd(dt)
    gmst = math.radians((280.46061837
                         + 360.98564736629 * (jd - 2451545.0)) % 360)
    # ECI -> ECEF
    xe = math.cos(gmst) * x + math.sin(gmst) * y
    ye = -math.sin(gmst) * x + math.cos(gmst) * y
    ze = z
    lat, lon = math.radians(LAT), math.radians(LON)
    re = 6378.137
    ox, oy, oz = (re * math.cos(lat) * math.cos(lon),
                  re * math.cos(lat) * math.sin(lon), re * math.sin(lat))
    dx, dy, dz = xe - ox, ye - oy, ze - oz
    south = (math.sin(lat) * math.cos(lon) * dx
             + math.sin(lat) * math.sin(lon) * dy - math.cos(lat) * dz)
    east = -math.sin(lon) * dx + math.cos(lon) * dy
    up = (math.cos(lat) * math.cos(lon) * dx
          + math.cos(lat) * math.sin(lon) * dy + math.sin(lat) * dz)
    rng = math.sqrt(dx * dx + dy * dy + dz * dz)
    alt = math.degrees(math.asin(up / rng))
    az = math.degrees(math.atan2(east, -south)) % 360
    # ISS illuminata dal Sole? (ombra cilindrica approssimata)
    sun_lon = math.radians(_sun_ecliptic_lon(dt))
    eps = math.radians(23.439)
    sx = math.cos(sun_lon)
    sy = math.sin(sun_lon) * math.cos(eps)
    sz = math.sin(sun_lon) * math.sin(eps)
    dot = x * sx + y * sy + z * sz
    perp2 = x * x + y * y + z * z - dot * dot
    sunlit = dot > 0 or perp2 > re * re
    return alt, az, sunlit


def next_iss_pass(tle, start, hours=72):
    """Primo passaggio visibile: buio a Como, ISS illuminata, alta."""
    best = None
    t = start
    end = start + timedelta(hours=hours)
    while t < end:
        alt, az, sunlit = _iss_altaz(tle, t)
        if alt > 15 and sunlit and sun_altitude(t) < -6:
            if best is None or alt > best[1]:
                best = (t, alt, az)
        elif best is not None:
            break
        t += timedelta(seconds=30)
    if best is None:
        return None
    t, alt, az = best
    return {"time_utc": t.isoformat(), "max_altitude_deg": round(alt),
            "direction": DIRS[int((az + 22.5) // 45) % 8]}


class SkyService:
    def __init__(self, config, opener=None):
        self.config = config
        self.opener = opener
        self._tle = None
        self._tle_at = 0.0
        self._iss_cache = None

    def _fetch_tle(self):
        if self._tle and time.monotonic() - self._tle_at < 6 * 3600:
            return self._tle, False
        try:
            req = urllib.request.Request(
                TLE_URL, headers={"User-Agent": "Lario-Wall/1.0 (uso domestico)"})
            open_fn = self.opener or urllib.request.urlopen
            with open_fn(req, timeout=15) as resp:
                text = resp.read().decode("utf-8", "replace")
            self._tle = parse_tle(text)
            self._tle_at = time.monotonic()
            return self._tle, False
        except Exception:
            if self._tle:
                return self._tle, True
            return None, True

    def sky(self, now=None):
        tz = ZoneInfo(self.config.get("timezone", "Europe/Rome"))
        now_local = now or datetime.now(tz)
        now_utc = now_local.astimezone(timezone.utc)
        m = moon(now_utc)
        day_start = now_local.replace(hour=0, minute=0, second=0,
                                      microsecond=0).astimezone(timezone.utc)
        rise, sett = _crossing_times(m.pop("_ra"), m.pop("_dec"), day_start)
        fmt = lambda t: (t.astimezone(tz).strftime("%H:%M")
                         if t else None)
        m["rise"] = fmt(rise)
        m["set"] = fmt(sett)
        # Pianeti: valutati 45 minuti dopo il tramonto di oggi
        # (o adesso, se è già sera).
        evening = now_local.replace(hour=18, minute=0, second=0,
                                    microsecond=0)
        probe = max(now_local, evening)
        while sun_altitude(probe.astimezone(timezone.utc)) > -3:
            probe += timedelta(minutes=15)
            if probe.hour >= 23:
                break
        planet_list = planets(probe.astimezone(timezone.utc))
        tle, stale = self._fetch_tle()
        if tle is None:
            iss = {"available": False,
                   "message": "Passaggi ISS non disponibili ora: "
                              "la fonte dei dati orbitali non risponde. "
                              "Riprovo da solo."}
        else:
            passage = next_iss_pass(tle, now_utc)
            if passage:
                when = datetime.fromisoformat(
                    passage["time_utc"]).astimezone(tz)
                iss = {"available": True, "stale": stale,
                       "time": when.strftime("%H:%M"),
                       "date": when.date().isoformat(),
                       "direction": passage["direction"],
                       "max_altitude_deg": passage["max_altitude_deg"]}
            else:
                iss = {"available": True, "stale": stale, "time": None,
                       "message": "Nessun passaggio ben visibile "
                                  "nelle prossime notti."}
        return {"moon": m, "planets": planet_list,
                "planets_at": probe.strftime("%H:%M"),
                "shower": next_shower(now_local.date()), "iss": iss,
                "source": "Calcoli locali · dati orbitali CelesTrak"}
