import copy, json, math, os
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH=os.path.join(ROOT,"config.json")
MODULES={
 "meteo":{"label":"Como ora: orologio e meteo","default":True},
 "aria":{"label":"Aria, pollini e UV","default":True},
 "lago":{"label":"Livello del lago di Como","default":True},
 "fine_settimana":{"label":"Meteo del fine settimana","default":True},
 "sole_luna":{"label":"Sole e festività","default":True},
 "cielo":{"label":"Cielo di stasera (Luna, pianeti, ISS)","default":True},
 "stelle":{"label":"Stelle sopra Como (mappa)","default":True},
 "terremoti":{"label":"Terremoti INGV sopra soglia","default":True},
 "raspberry":{"label":"Raspberry (come sta il Pi sempre acceso)","default":True},
 "consumi":{"label":"Consumi stimati (Raspberry e monitor)","default":True},
 "lan":{"label":"Dispositivi sulla rete di casa (LAN)","default":True},
 "pihole":{"label":"Pi-hole (spento per ora)","default":False},
 "traffico":{"label":"Traffico TomTom (spento per ora)","default":False},
 "webcam":{"label":"Webcam del lago (scatti, non video)","default":True},
}
WEBCAMS={
 "como":{"label":"Como da Brunate","slug":"como","default":True},
 "sala-comacina":{"label":"Sala Comacina e Isola Comacina","slug":"sala-comacina","default":True},
 "lenno":{"label":"Lenno verso Bellagio","slug":"lenno","default":False},
 "tremezzo":{"label":"Tremezzo verso Bellagio","slug":"tremezzo","default":True},
 "varenna":{"label":"Varenna e centro lago","slug":"varenna","default":False},
 "bellano":{"label":"Bellano verso Menaggio","slug":"bellano","default":False},
 "colico":{"label":"Colico, alto lago","slug":"colico","default":False},
 "domaso":{"label":"Domaso, alto lago","slug":"domaso","default":False},
}
DEFAULTS={
 "modules":{k:v["default"] for k,v in MODULES.items()},
 "webcams":{k:v["default"] for k,v in WEBCAMS.items()},
 "display":{"theme":"automatico","rotation_seconds":25,"night_dim_start":"22:30","night_dim_end":"07:00","standby_start":"23:30","standby_end":"07:00","brightness_percent":100},
 "places":{"como":{"name":"Como","lat":45.8081,"lon":9.0852},"valtellina":{"name":"Sondrio (Valtellina)","lat":46.1709,"lon":9.8695}},
 "earthquakes":{"min_magnitude":2.5,"radius_km":300},
 "power":{"raspberry_watts":3.5,"monitor_watts":37},
 "startup":{"autostart":True},
 "network":{"internet_host":"1.1.1.1"},
 # Local-only secrets: never returned by the API, never in GitHub.
 "pihole":{"host":"","app_password":""},
 "tomtom":{"api_key":"","from_lat":45.5978,"from_lon":8.9652,"to_lat":45.8081,"to_lon":9.0852},
}
def _merge(base,over):
    out=copy.deepcopy(base)
    if isinstance(over,dict):
        for k,v in over.items():
            if k in out and isinstance(out[k],dict) and isinstance(v,dict): out[k]=_merge(out[k],v)
            elif k in out: out[k]=v
    return out
def load_config(path=CONFIG_PATH):
    try:
        with open(path,encoding="utf-8") as f: saved=json.load(f)
    except Exception: return copy.deepcopy(DEFAULTS)
    # Migrazione: la vecchia pagina "Casa e rete" (rete) e' diventata
    # "Raspberry": chi l'aveva spenta non se la ritrova accesa.
    if isinstance(saved,dict) and isinstance(saved.get("modules"),dict):
        mods=saved["modules"]
        if "raspberry" not in mods and isinstance(mods.get("rete"),bool):
            mods["raspberry"]=mods["rete"]
    return _merge(DEFAULTS,saved)
def save_config(cfg,path=CONFIG_PATH):
    tmp=path+".tmp"
    with open(tmp,"w",encoding="utf-8") as f: json.dump(cfg,f,ensure_ascii=False,indent=2)
    os.replace(tmp,path)
    try: os.chmod(path,0o600)
    except OSError: pass
def public_config(cfg):
    return {"modules":dict(cfg["modules"]),"display":dict(cfg["display"]),
            "earthquakes":dict(cfg["earthquakes"]),"power":dict(cfg["power"]),
            "startup":dict(cfg.get("startup",{"autostart":True})),
            "module_labels":{k:v["label"] for k,v in MODULES.items()},
            "webcams":dict(cfg.get("webcams",{})),
            "webcam_labels":{k:v["label"] for k,v in WEBCAMS.items()},
            "pihole_configured":bool(cfg["pihole"].get("host") and cfg["pihole"].get("app_password")),
            "tomtom_configured":bool(cfg["tomtom"].get("api_key"))}
def apply_settings(cfg,payload):
    """Closed whitelist. Returns list of applied keys; secrets are not settable here."""
    applied=[]
    if not isinstance(payload,dict): return applied
    mods=payload.get("modules")
    if isinstance(mods,dict):
        for k,v in mods.items():
            if k in MODULES and isinstance(v,bool): cfg["modules"][k]=v; applied.append("modules."+k)
    cams=payload.get("webcams")
    if isinstance(cams,dict):
        for k,v in cams.items():
            if k in WEBCAMS and isinstance(v,bool): cfg["webcams"][k]=v; applied.append("webcams."+k)
    disp=payload.get("display")
    if isinstance(disp,dict):
        if disp.get("theme") in ("automatico","eink","nero"): cfg["display"]["theme"]=disp["theme"]; applied.append("display.theme")
        for key,lo,hi in (("rotation_seconds",8,300),("brightness_percent",20,100)):
            v=disp.get(key)
            if isinstance(v,(int,float)) and not isinstance(v,bool) and lo<=v<=hi:
                cfg["display"][key]=int(v); applied.append("display."+key)
        for key in ("night_dim_start","night_dim_end","standby_start","standby_end"):
            v=disp.get(key)
            if isinstance(v,str) and len(v)==5 and v[2]==":" and v[:2].isdigit() and v[3:].isdigit() and int(v[:2])<24 and int(v[3:])<60:
                cfg["display"][key]=v; applied.append("display."+key)
    eq=payload.get("earthquakes")
    if isinstance(eq,dict):
        v=eq.get("min_magnitude")
        if isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) and 0<=v<=7: cfg["earthquakes"]["min_magnitude"]=float(v); applied.append("earthquakes.min_magnitude")
    power=payload.get("power")
    if isinstance(power,dict):
        for key,hi in (("raspberry_watts",30),("monitor_watts",200)):
            v=power.get(key)
            if isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) and 0<=v<=hi:
                cfg["power"][key]=float(v); applied.append("power."+key)
    startup=payload.get("startup")
    if isinstance(startup,dict) and isinstance(startup.get("autostart"),bool):
        cfg.setdefault("startup",{"autostart":True})["autostart"]=startup["autostart"]
        applied.append("startup.autostart")
    return applied
