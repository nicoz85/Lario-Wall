"""Stima locale dei consumi di Raspberry e monitor.

Non e' una misura: moltiplica le ore dall'ultimo avvio del Raspberry
per le potenze stimate impostate in Configurazione. Il monitor viene
calcolato per le stesse ore del Raspberry.
"""

def uptime_seconds(path="/proc/uptime"):
    try:
        with open(path,encoding="utf-8") as f:
            return max(0,int(float(f.read().split()[0])))
    except Exception:
        return None

def _kwh(watts,hours):
    return round(watts*hours/1000,3)

def estimate(cfg,uptime=None):
    power=cfg.get("power",{}) if isinstance(cfg,dict) else {}
    raspberry_w=float(power.get("raspberry_watts",3.5))
    monitor_w=float(power.get("monitor_watts",37))
    total_w=raspberry_w+monitor_w
    seconds=uptime_seconds() if uptime is None else uptime
    hours=None if seconds is None else seconds/3600
    devices={
        "raspberry":{"name":"Raspberry Pi 3 B+","watts":raspberry_w},
        "monitor":{"name":"Monitor Acer X193W","watts":monitor_w},
        "total":{"name":"Lario-Wall completa","watts":total_w},
    }
    for device in devices.values():
        watts=device["watts"]
        device["session_kwh"]=None if hours is None else _kwh(watts,hours)
        device["projections_kwh"]={
            "day":_kwh(watts,24),
            "days_30":_kwh(watts,24*30),
            "days_365":_kwh(watts,24*365),
        }
    return {
        "uptime_seconds":seconds,
        "uptime_hours":None if hours is None else round(hours,3),
        "raspberry":devices["raspberry"],
        "monitor":devices["monitor"],
        "total":devices["total"],
    }
