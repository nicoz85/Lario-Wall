import json,os,subprocess
from datetime import datetime
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from zoneinfo import ZoneInfo
from . import astro,network,sources
from .config import ROOT,apply_settings,load_config,public_config,save_config
TZ=ZoneInfo("Europe/Rome")
SOURCES={"meteo":"Open-Meteo (modelli meteo europei)","aria":"Open-Meteo / CAMS Copernicus",
"lago":"ARPA Lombardia, open data Regione Lombardia","fine_settimana":"Open-Meteo",
"sole_luna":"Calcolo locale sul Raspberry","terremoti":"INGV, servizio ufficiale FDSN",
"rete":"Misure del Raspberry in casa","pihole":"Pi-hole locale","traffico":"TomTom Traffic"}
def version():
    try:
        out=subprocess.run(["git","-C",ROOT,"rev-parse","--short","HEAD"],capture_output=True,text=True,timeout=5)
        return out.stdout.strip() or "sviluppo"
    except Exception: return "sviluppo"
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
        for key in ("como","argegno","valtellina"):
            p=cfg["places"][key]; w=sources.shape_weather(sources.weather(p),p)
            result.append({"place":p["name"],"days":w["days"]})
        return {"places":result}
    add("fine_settimana",3600,weekend)
    if mods.get("sole_luna"):
        offset=now.utcoffset().total_seconds()/3600
        out["sole_luna"]={"data":{"sun":astro.sun_times(now.date(),como["lat"],como["lon"],offset),
            "moon":astro.moon_phase(now),"holidays":astro.next_holidays(now.date())},
            "updated_at":now.isoformat(),"stale":False,"error":None,"source":SOURCES["sole_luna"]}
    add("terremoti",900,lambda:sources.earthquakes(cfg))
    add("rete",120,lambda:network.measure(cfg))
    add("pihole",300,lambda:sources.pihole(cfg))
    add("traffico",600,lambda:sources.traffic(cfg))
    return out
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def send_json(self,obj,code=200):
        body=json.dumps(obj,ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        cfg=load_config()
        if self.path=="/api/health": return self.send_json({"ok":True,"version":version()})
        if self.path=="/api/settings": return self.send_json({**public_config(cfg),"version":version()})
        if self.path=="/api/state":
            return self.send_json({"now":datetime.now(TZ).isoformat(),"settings":public_config(cfg),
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
        if self.path!="/api/settings": return self.send_json({"error":"non trovato"},404)
        try:
            length=int(self.headers.get("Content-Length",0)); payload=json.loads(self.rfile.read(length) or b"{}")
        except Exception: return self.send_json({"error":"richiesta non valida"},400)
        cfg=load_config(); applied=apply_settings(cfg,payload); save_config(cfg)
        return self.send_json({"ok":True,"applied":applied,"settings":public_config(cfg)})
def main():
    port=int(os.environ.get("LARIO_WALL_PORT","8766"))
    print("Lario-Wall su http://127.0.0.1:%d"%port,flush=True)
    ThreadingHTTPServer(("127.0.0.1",port),Handler).serve_forever()
if __name__=="__main__": main()
