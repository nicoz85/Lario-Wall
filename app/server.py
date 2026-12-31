import json,os,subprocess,urllib.error
from datetime import datetime
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from zoneinfo import ZoneInfo
from . import astro,autostart,consumi,network,raspberry,sky,sources
from .connectivity import ConnectivityService
from .stars import StarsService
from .config import ROOT,WEBCAMS,apply_settings,load_config,public_config,save_config
TZ=ZoneInfo("Europe/Rome")
SKY=sky.SkyService({"timezone":"Europe/Rome"})
STARS=StarsService({"timezone":"Europe/Rome"})
ONLINE=ConnectivityService()
SOURCES={"meteo":"Open-Meteo (modelli meteo europei)","aria":"Open-Meteo / CAMS Copernicus",
"lago":"ARPA Lombardia, open data Regione Lombardia","fine_settimana":"Open-Meteo",
"sole_luna":"Calcolo locale · UV massimo Open-Meteo","cielo":"Calcoli locali · dati orbitali CelesTrak",
"stelle":"Calcolo locale per Como · stelle brillanti, selezione manuale","terremoti":"INGV, servizio ufficiale FDSN",
"raspberry":"Misure locali del Raspberry","consumi":"Stima locale da potenze impostate in Configurazione","pihole":"Pi-hole locale","traffico":"TomTom Traffic",
"webcam":"Valtline Webcam (scatti)","lan":"Scansione attiva del Raspberry sulla rete di casa"}
def _git(*args,timeout=15):
    return subprocess.run(["git","-C",ROOT,*args],capture_output=True,text=True,timeout=timeout)
def version():
    try: return _git("rev-parse","--short","HEAD",timeout=5).stdout.strip() or "sviluppo"
    except Exception: return "sviluppo"
def version_info():
    info={"version":version(),"date":""}
    try:
        out=_git("log","-1","--format=%cs",timeout=5)
        info["date"]=out.stdout.strip()
    except Exception: pass
    return info
def plain_error(e):
    if isinstance(e,urllib.error.HTTPError):
        if e.code==429: return "Fonte raggiunta ma limite di richieste superato per ora: riprova più tardi."
        if e.code in (401,403): return "Fonte raggiunta ma accesso rifiutato: controlla la configurazione sul Raspberry."
        return "La fonte ha risposto con un errore: riprova tra qualche minuto."
    if isinstance(e,(urllib.error.URLError,TimeoutError,OSError)):
        return "Fonte non raggiungibile: controlla la connessione internet del Raspberry."
    return "Verifica non riuscita: riprova tra qualche minuto."
def check_source(name,cfg):
    """Fresh on-demand check, bypassing cache. Plain Italian, no secrets."""
    como=cfg["places"]["como"]
    try:
        if name=="meteo":
            d=sources.shape_weather(sources.weather(como),como)
            return True,"Meteo funziona: Como %s°, %s."%(d["temp"],d["label"].lower())
        if name=="aria":
            d=sources.air(como)
            return True,"Aria funziona: indice AQI %s (%s)."%(d["aqi"],d["aqi_label"].lower())
        if name=="lago":
            d=sources.lake()
            return True,"Lago funziona: %s cm a %s."%(d["level_cm"],d["station"])
        if name=="fine_settimana":
            for key in ("como","valtellina"):
                p=cfg["places"][key]; sources.shape_weather(sources.weather(p),p)
            return True,"Fine settimana funziona: Como e Sondrio rispondono."
        if name=="sole_luna":
            try:
                uv=sources.uv_max(como)
                return True,"Sole e festività funziona: calcoli locali attivi, UV massimo oggi %s (%s)."%(str(uv["uv_max"]).replace(".",","),uv["uv_label"])
            except Exception:
                return False,"Calcoli locali attivi, ma la fonte UV Open-Meteo non risponde ora: la pagina resta con i dati del Sole."
        if name=="cielo":
            d=SKY.sky()
            iss=d["iss"]
            if iss.get("available") and iss.get("time"):
                return True,"Cielo funziona: calcoli locali attivi, prossimo passaggio ISS alle %s verso %s."%(iss["time"],iss["direction"])
            if iss.get("available"):
                return True,"Cielo funziona: calcoli locali attivi, nessun passaggio ISS ben visibile nelle prossime notti."
            return False,"Calcoli locali attivi, ma la fonte dei dati orbitali ISS non risponde ora: riprovo da solo."
        if name=="stelle":
            d=STARS.stars()
            if d.get("available"):
                best=", ".join(b["name"] for b in d.get("best",[])[:3])
                return True,"Stelle funziona: mappa calcolata in locale per Como%s."%(
                    ", meglio visibili ora "+best if best else "")
            return False,d.get("message","Mappa delle stelle non disponibile ora.")
        if name=="terremoti":
            d=sources.earthquakes(cfg)
            return True,"INGV funziona: %d eventi sopra soglia entro %s km."%(len(d["events"]),d["radius_km"])
        if name=="raspberry":
            d=raspberry.measure()
            conn=d["connection"].get("name") or "rete non rilevata"
            temp=("%.1f °C"%d["temp_c"]).replace(".",",") if d["temp_c"] is not None else "temperatura non rilevata"
            router="%s ms"%d["router_ms"] if d["router_ms"] is not None else "router non raggiungibile"
            msg="Raspberry: %s, alimentazione %s (%s), rete %s, router %s."%(
                temp,d["power"]["label"],d["power"]["note"],conn,router)
            return d["power"]["status"] in ("ok","sconosciuta") and d["router_ms"] is not None,msg
        if name=="consumi":
            d=consumi.estimate(cfg)
            total=str(d["total"]["watts"]).replace(".",",")
            session=("%.2f kWh dall'ultimo avvio"%d["total"]["session_kwh"]).replace(".",",") if d["total"]["session_kwh"] is not None else "tempo di accensione non rilevato"
            return True,"Consumi stimati: potenza stimata totale %s W, %s. Stima, non misura."%(total,session)
        if name=="lan":
            d=network.scan_lan()
            return True,"LAN funziona: %d dispositivi attivi su %s."%(len(d["devices"]),d["subnet"])
        if name=="webcam":
            selected=[k for k,v in cfg.get("webcams",{}).items() if v]
            if not selected: return False,"Nessuna webcam selezionata nelle impostazioni."
            req=urllib.request.Request("https://webcam.valtline.it/api/webcam/%s/latest"%WEBCAMS[selected[0]]["slug"],
                                       headers={"User-Agent":"Lario-Wall/1.0 (uso domestico)"},method="HEAD")
            with urllib.request.urlopen(req,timeout=10) as r: r.read(1)
            return True,"Webcam funzionano: %d selezionate, scatti Valtline raggiungibili."%len(selected)
        if name=="pihole":
            if not (cfg["pihole"].get("host") and cfg["pihole"].get("app_password")):
                return False,"Pi-hole non configurato sul Raspberry: nessuna richiesta fatta."
            sources.pihole(cfg); return True,"Pi-hole funziona: statistiche lette dal Pi locale."
        if name=="traffico":
            if not cfg["tomtom"].get("api_key"):
                return False,"TomTom non configurato sul Raspberry: nessuna richiesta fatta."
            d=sources.traffic(cfg)
            return True,"TomTom funziona: Cerro Maggiore → Como %s minuti."%d["minutes"]
    except Exception as e:
        return False,plain_error(e)
    return False,"Modulo sconosciuto."
def update_check():
    info=version_info()
    try:
        local=_git("rev-parse","HEAD").stdout.strip()
        out=_git("ls-remote","origin","main",timeout=20)
        remote=out.stdout.split()[0] if out.stdout.split() else ""
        if not local or not remote: raise ValueError("vuoto")
        if local==remote:
            return {**info,"update_available":False,"message":"Lario-Wall è aggiornata all'ultima versione."}
        return {**info,"update_available":True,"latest":remote[:7],
                "message":"Aggiornamento disponibile: versione %s su GitHub."%remote[:7]}
    except Exception:
        return {**info,"update_available":False,
                "message":"Non riesco a raggiungere GitHub per il controllo: riprova tra qualche minuto."}
def start_update():
    os.makedirs(os.path.join(ROOT,"data"),exist_ok=True)
    log=open(os.path.join(ROOT,"data","update.log"),"ab")
    subprocess.Popen(["bash","scripts/update.sh"],cwd=ROOT,stdout=log,stderr=log,
                     stdin=subprocess.DEVNULL,start_new_session=True)
def exit_kiosk():
    # Flag first: the autostart supervisor must know this exit is wanted
    # and stay on the desktop instead of relaunching Chromium.
    try: autostart.mark_intentional_exit()
    except OSError: pass
    # Only the dedicated Lario-Wall Chromium profile, nothing else.
    subprocess.run(["pkill","-f","lariowall-chromium"],capture_output=True,timeout=5)
def module_state(cfg):
    mods=cfg["modules"]; now=datetime.now(TZ); out={}
    def add(name,ttl,loader):
        if not mods.get(name): return
        data,stamp,stale,error=sources.cached(name,ttl,loader)
        out[name]={"data":data,"updated_at":stamp,"stale":stale,"error":error,"source":SOURCES[name]}
    como=cfg["places"]["como"]
    add("meteo",1800,lambda:sources.shape_weather(sources.weather(como),como))
    add("aria",3600,lambda:sources.air(como))
    add("lago",1800,sources.lake)
    def weekend():
        result=[]
        for key in ("como","valtellina"):
            p=cfg["places"][key]; w=sources.shape_weather(sources.weather(p),p)
            result.append({"place":p["name"],"days":w["days"]})
        return {"places":result}
    add("fine_settimana",3600,weekend)
    def sole_festivita():
        moment=datetime.now(TZ)
        offset=moment.utcoffset().total_seconds()/3600
        try: uv=sources.uv_max(como)
        except Exception: uv={"uv_max":None,"uv_label":None}
        return {"sun":astro.sun_day(moment.date(),como["lat"],como["lon"],offset),
                "uv":uv,"season":astro.next_season(moment.date()),
                "holidays":astro.next_holidays(moment.date(),count=4)}
    add("sole_luna",1800,sole_festivita)
    add("cielo",1800,SKY.sky)
    add("stelle",300,STARS.stars)
    add("terremoti",900,lambda:sources.earthquakes(cfg))
    add("raspberry",60,raspberry.measure)
    if mods.get("consumi"):
        out["consumi"]={"data":consumi.estimate(cfg),"updated_at":now.isoformat(),
                        "stale":False,"error":None,"source":SOURCES["consumi"]}
    add("lan",600,network.scan_lan)
    add("pihole",300,lambda:sources.pihole(cfg))
    add("traffico",600,lambda:sources.traffic(cfg))
    if mods.get("webcam"):
        for cam_id,cam in WEBCAMS.items():
            if cfg.get("webcams",{}).get(cam_id):
                out["webcam_"+cam_id]={"data":{"name":cam["label"],
                    "image_url":"https://webcam.valtline.it/api/webcam/%s/latest"%cam["slug"]},
                    "updated_at":now.isoformat(),"stale":False,"error":None,"source":SOURCES["webcam"]}
    return out
def settings_payload(cfg):
    return {**public_config(cfg),**autostart.autostart_status(cfg)}
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def send_json(self,obj,code=200):
        body=json.dumps(obj,ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        cfg=load_config()
        if self.path=="/api/health": return self.send_json({"ok":True,"version":version()})
        if self.path=="/api/settings": return self.send_json({**settings_payload(cfg),"version":version()})
        if self.path=="/api/version": return self.send_json(version_info())
        if self.path=="/api/online": return self.send_json(ONLINE.online())
        if self.path=="/api/update-check": return self.send_json(update_check())
        if self.path.startswith("/api/check/"):
            name=self.path.split("/")[-1]; ok,msg=check_source(name,cfg)
            return self.send_json({"ok":ok,"module":name,"message":msg})
        if self.path=="/api/state":
            return self.send_json({"now":datetime.now(TZ).isoformat(),"settings":settings_payload(cfg),
                                   "version":version(),"modules":module_state(cfg)})
        path="/index.html" if self.path in ("/","/config") else self.path.split("?")[0]
        full=os.path.normpath(os.path.join(ROOT,"static",path.lstrip("/")))
        if not full.startswith(os.path.join(ROOT,"static")) or not os.path.isfile(full):
            self.send_response(404); self.end_headers(); return
        types={".html":"text/html; charset=utf-8",".css":"text/css",".js":"text/javascript"}
        body=open(full,"rb").read()
        self.send_response(200); self.send_header("Content-Type",types.get(os.path.splitext(full)[1],"text/plain"))
        self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_POST(self):
        if self.path=="/api/update":
            start_update(); return self.send_json({"ok":True,"message":"Aggiornamento avviato."})
        if self.path=="/api/exit":
            self.send_json({"ok":True,"message":"Uscita al desktop."}); exit_kiosk(); return
        if self.path!="/api/settings": return self.send_json({"error":"non trovato"},404)
        try:
            length=int(self.headers.get("Content-Length",0)); payload=json.loads(self.rfile.read(length) or b"{}")
        except Exception: return self.send_json({"error":"richiesta non valida"},400)
        cfg=load_config(); applied=apply_settings(cfg,payload); save_config(cfg)
        message=None
        if "startup.autostart" in applied:
            enabled=bool(cfg.get("startup",{}).get("autostart",True))
            try:
                autostart.sync_autostart(enabled)
                message=("Avvio automatico acceso: Lario-Wall partira' da sola al prossimo login sul desktop."
                         if enabled else
                         "Avvio automatico spento: al prossimo login restera' il desktop. La dashboard aperta ora non viene chiusa.")
            except OSError:
                message="Interruttore salvato, ma non sono riuscito ad aggiornare il file di avvio automatico sul Raspberry."
        return self.send_json({"ok":True,"applied":applied,"message":message,
                               "settings":settings_payload(cfg)})
def main():
    port=int(os.environ.get("LARIO_WALL_PORT","8766"))
    print("Lario-Wall su http://127.0.0.1:%d"%port,flush=True)
    ThreadingHTTPServer(("127.0.0.1",port),Handler).serve_forever()
if __name__=="__main__": main()
