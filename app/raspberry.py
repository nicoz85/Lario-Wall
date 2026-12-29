"""Misure locali del Raspberry Pi per la pagina Raspberry.

Solo letture locali: /proc, /sys, /etc/os-release e, se presente,
vcgencmd (alimentazione/throttling). Nessuna chiave, nessuna rete
esterna; l'unico ping e' verso il router di casa.
"""
import os,platform,re,struct,subprocess
from . import network

def _read(path):
    try:
        with open(path,errors="ignore") as f: return f.read()
    except OSError:
        return ""

def parse_meminfo(text):
    vals={}
    for line in text.splitlines():
        m=re.match(r"(MemTotal|MemAvailable|MemFree):\s+(\d+)\s*kB",line)
        if m: vals[m.group(1)]=int(m.group(2))
    total=vals.get("MemTotal")
    avail=vals.get("MemAvailable",vals.get("MemFree"))
    if not total or avail is None: return None
    return {"available_mb":round(avail/1024),"total_mb":round(total/1024)}

def parse_os_release(text,machine=None,bits=None):
    vals={}
    for line in text.splitlines():
        if "=" in line:
            k,v=line.split("=",1); vals[k.strip()]=v.strip().strip('"')
    name=vals.get("NAME","")
    # Raspberry Pi OS dichiara NAME="Debian GNU/Linux": sullo schermo
    # serve il nome corto, con numero e codename (es. Debian 12 Bookworm).
    if "Debian" in name: name="Debian"
    elif name: name=name.split()[0]
    version=(vals.get("VERSION_ID") or "").strip()
    codename=(vals.get("VERSION_CODENAME") or "").strip().capitalize()
    if bits is None:
        machine=machine or platform.machine()
        bits=64 if machine in ("aarch64","arm64","x86_64","amd64") else struct.calcsize("P")*8
    return {"name":name or None,"version":version or None,
            "codename":codename or None,"bits":bits}

# Bit di "vcgencmd get_throttled" (documentazione Raspberry Pi):
# 0 sottotensione ora, 1 frequenza limitata ora, 2 throttling ora,
# 3 limite termico morbido ora; 16-19 gli stessi eventi avvenuti
# dall'accensione.
_POWER_NOW={0:"calo di tensione ora",1:"frequenza limitata ora",
            2:"rallentato ora (throttling)",3:"limite termico ora"}
_POWER_PAST={16:"calo di tensione dall'accensione",
             17:"frequenza limitata dall'accensione",
             18:"rallentamento dall'accensione",
             19:"limite termico dall'accensione"}

def parse_throttled(text):
    m=re.search(r"throttled=(0x[0-9a-fA-F]+|\d+)",text or "")
    if not m: return None
    raw=int(m.group(1),0)
    now=[label for bit,label in _POWER_NOW.items() if raw>>bit & 1]
    past=[label for bit,label in _POWER_PAST.items() if raw>>bit & 1]
    if now:
        status,label,note="problema","Attenzione","; ".join(now)
    elif past:
        status,label,note="passato","Da controllare","; ".join(past)
    else:
        status,label,note="ok","OK","nessun calo rilevato"
    return {"available":True,"raw":hex(raw),"status":status,
            "label":label,"note":note,"now":now,"past":past}

def power():
    for cmd in (["vcgencmd","get_throttled"],
                ["/usr/bin/vcgencmd","get_throttled"],
                ["/opt/vc/bin/vcgencmd","get_throttled"]):
        try:
            out=subprocess.run(cmd,capture_output=True,text=True,timeout=5)
            parsed=parse_throttled(out.stdout+out.stderr)
            if parsed: return parsed
        except Exception:
            pass
    return {"available":False,"raw":None,"status":"sconosciuta",
            "label":"Non rilevata","note":"vcgencmd non disponibile",
            "now":[],"past":[]}

def cpu_freq_ghz():
    for cpu in range(8):
        text=_read("/sys/devices/system/cpu/cpu%d/cpufreq/scaling_cur_freq"%cpu)
        if text.strip().isdigit():
            return round(int(text.strip())/1000000,2)
    try:
        out=subprocess.run(["vcgencmd","measure_clock","arm"],
                           capture_output=True,text=True,timeout=5).stdout
        m=re.search(r"=(\d+)",out)
        if m: return round(int(m.group(1))/1000000000,2)
    except Exception:
        pass
    m=re.search(r"cpu MHz\s*:\s*([\d.]+)",_read("/proc/cpuinfo"))
    return round(float(m.group(1))/1000,2) if m else None

def temperature():
    for zone in range(4):
        text=_read("/sys/class/thermal/thermal_zone%d/temp"%zone).strip()
        if text.lstrip("-").isdigit():
            temp=round(int(text)/1000,1)
            label="normale" if temp<70 else "calda" if temp<80 else "molto calda"
            return temp,label
    try:
        out=subprocess.run(["vcgencmd","measure_temp"],
                           capture_output=True,text=True,timeout=5).stdout
        m=re.search(r"temp=([\d.]+)",out)
        if m:
            temp=round(float(m.group(1)),1)
            label="normale" if temp<70 else "calda" if temp<80 else "molto calda"
            return temp,label
    except Exception:
        pass
    return None,None

def measure():
    conn=network.connection_name()
    wifi=network.wifi() if conn.get("type")=="wifi" else None
    temp,temp_label=temperature()
    try: load=round(os.getloadavg()[0],2)
    except Exception: load=None
    try: uptime=int(float(_read("/proc/uptime").split()[0]))
    except Exception: uptime=None
    disk=None
    try:
        s=os.statvfs("/")
        disk={"free_gb":round(s.f_bavail*s.f_frsize/1073741824,1),
              "total_gb":round(s.f_blocks*s.f_frsize/1073741824,1)}
    except Exception:
        pass
    gw=network.gateway()
    ping_router=network.ping(gw,count=3) if gw else None
    return {
        "connection":conn,
        "ip":network.local_ip(),
        "signal_dbm":round(wifi["signal_dbm"]) if wifi else None,
        "temp_c":temp,"temp_label":temp_label,
        "power":power(),
        "cpu_ghz":cpu_freq_ghz(),"load_1m":load,
        "memory":parse_meminfo(_read("/proc/meminfo")),
        "disk":disk,
        "uptime_seconds":uptime,
        "os":parse_os_release(_read("/etc/os-release")),
        "gateway":gw,
        "router_ms":(round(ping_router["avg_ms"]) if ping_router
                     and ping_router.get("avg_ms") is not None else None),
        "router_loss_percent":ping_router["loss_percent"] if ping_router else None,
    }
