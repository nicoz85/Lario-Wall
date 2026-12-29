import json,math,time,urllib.parse,urllib.request
from datetime import datetime,timezone
CACHE={}
WMO={0:"Sereno",1:"Quasi sereno",2:"Parzialmente nuvoloso",3:"Nuvoloso",45:"Nebbia",48:"Nebbia con brina",
51:"Pioviggine leggera",53:"Pioviggine",55:"Pioviggine intensa",56:"Pioviggine gelata",57:"Pioviggine gelata",
61:"Pioggia leggera",63:"Pioggia",65:"Pioggia forte",66:"Pioggia gelata",67:"Pioggia gelata",
71:"Neve leggera",73:"Neve",75:"Neve forte",77:"Granelli di neve",80:"Rovesci leggeri",81:"Rovesci",
82:"Rovesci violenti",85:"Rovesci di neve",86:"Rovesci di neve forti",95:"Temporale",96:"Temporale con grandine",99:"Temporale con grandine forte"}
def fetch_json(url,timeout=15):
    req=urllib.request.Request(url,headers={"User-Agent":"Lario-Wall/1.0 (uso domestico)"})
    with urllib.request.urlopen(req,timeout=timeout) as r: return json.loads(r.read().decode("utf-8"))
def cached(key,ttl,loader):
    now=time.time(); hit=CACHE.get(key)
    if hit and now-hit[0]<ttl: return hit[1],hit[2],False,None
    try:
        data=loader(); stamp=datetime.now(timezone.utc).isoformat()
        CACHE[key]=(now,data,stamp); return data,stamp,False,None
    except Exception as e:
        if hit: return hit[1],hit[2],True,"Fonte non raggiungibile ora: mostro gli ultimi dati salvati."
        return None,None,False,"Fonte non raggiungibile: riproverò da solo tra qualche minuto."
def weather(place):
    q=urllib.parse.urlencode({"latitude":place["lat"],"longitude":place["lon"],"timezone":"Europe/Rome",
      "current":"temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m,wind_gusts_10m,precipitation",
      "hourly":"precipitation_probability","daily":"weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,sunrise,sunset","forecast_days":7})
    return fetch_json("https://api.open-meteo.com/v1/forecast?"+q)
def shape_weather(raw,place):
    c=raw["current"]; d=raw["daily"]
    days=[]
    for i in range(min(7,len(d["time"]))):
        days.append({"date":d["time"][i],"label":WMO.get(d["weather_code"][i],"—"),
          "min":round(d["temperature_2m_min"][i]),"max":round(d["temperature_2m_max"][i]),
          "rain_probability":d["precipitation_probability_max"][i]})
    return {"place":place["name"],"temp":round(c["temperature_2m"]),"feels":round(c["apparent_temperature"]),
      "label":WMO.get(c["weather_code"],"—"),"humidity":c["relative_humidity_2m"],
      "wind_kmh":round(c["wind_speed_10m"]),"gusts_kmh":round(c["wind_gusts_10m"]),
      "precipitation_mm":c["precipitation"],"days":days,
      "sunrise":d["sunrise"][0][-5:],"sunset":d["sunset"][0][-5:]}
def uv_max(place):
    """UV massimo previsto oggi a Como (Open-Meteo, nessuna chiave)."""
    q=urllib.parse.urlencode({"latitude":place["lat"],"longitude":place["lon"],
      "timezone":"Europe/Rome","daily":"uv_index_max","forecast_days":1})
    raw=fetch_json("https://api.open-meteo.com/v1/forecast?"+q)
    values=(raw.get("daily") or {}).get("uv_index_max") or []
    value=values[0] if values else None
    if value is None: raise ValueError("UV non disponibile")
    label=("basso" if value<3 else "moderato" if value<6 else
           "alto" if value<8 else "molto alto" if value<11 else "estremo")
    return {"uv_max":round(value,1),"uv_label":label}
def air(place):
    q=urllib.parse.urlencode({"latitude":place["lat"],"longitude":place["lon"],"timezone":"Europe/Rome",
      "current":"european_aqi,pm2_5,pm10,ozone,nitrogen_dioxide,uv_index,birch_pollen,grass_pollen,olive_pollen,ragweed_pollen,alder_pollen,mugwort_pollen"})
    raw=fetch_json("https://air-quality-api.open-meteo.com/v1/air-quality?"+q); c=raw["current"]
    aqi=c.get("european_aqi")
    label="—" if aqi is None else ("Buona" if aqi<=20 else "Discreta" if aqi<=40 else "Moderata" if aqi<=60 else "Scarsa" if aqi<=80 else "Molto scarsa" if aqi<=100 else "Pessima")
    pollen={}
    for key,name in (("birch_pollen","Betulla"),("grass_pollen","Graminacee"),("olive_pollen","Olivo"),("ragweed_pollen","Ambrosia"),("alder_pollen","Ontano"),("mugwort_pollen","Artemisia")):
        if c.get(key) is not None: pollen[name]=round(c[key],1)
    return {"aqi":aqi,"aqi_label":label,"pm2_5":c.get("pm2_5"),"pm10":c.get("pm10"),
            "ozone":c.get("ozone"),"no2":c.get("nitrogen_dioxide"),"uv":c.get("uv_index"),"pollen":pollen}
LAKE_SENSOR="8386"  # Valmadrera Malgrate, livello idrometrico, ARPA Lombardia open data
def lake():
    # Official open data: Regione Lombardia Socrata API, dataset Dati sensori meteo (647i-nhxk).
    q=urllib.parse.urlencode({"$limit":200,"idsensore":LAKE_SENSOR,"idoperatore":"1","$order":"data DESC"})
    rows=fetch_json("https://www.dati.lombardia.it/resource/647i-nhxk.json?"+q,timeout=25)
    rows=[r for r in rows if r.get("stato")=="VA" and float(r["valore"])>-100]
    if not rows: raise ValueError("nessun dato valido")
    latest=rows[0]; value=float(latest["valore"])
    # Trend vs roughly 24h earlier (10-minute samples -> ~144 rows back).
    trend=None
    if len(rows)>100: trend=round(value-float(rows[min(144,len(rows)-1)]["valore"]),1)
    return {"level_cm":value,"station":"Valmadrera Malgrate","reading_time_utc":latest["data"],"trend_24h_cm":trend}
def haversine_km(lat1,lon1,lat2,lon2):
    r=6371; p1,p2=math.radians(lat1),math.radians(lat2)
    a=math.sin(math.radians(lat2-lat1)/2)**2+math.cos(p1)*math.cos(p2)*math.sin(math.radians(lon2-lon1)/2)**2
    return 2*r*math.asin(math.sqrt(a))
def parse_ingv(text,como,min_mag,radius_km):
    events=[]
    for line in text.splitlines():
        if not line or line.startswith("#"): continue
        p=[x.strip() for x in line.split("|")]
        if len(p)<14: continue
        try:
            lat,lon,mag=float(p[2]),float(p[3]),float(p[10])
        except ValueError: continue
        dist=haversine_km(como["lat"],como["lon"],lat,lon)
        if mag>=min_mag and dist<=radius_km:
            events.append({"time_utc":p[1],"magnitude":mag,"depth_km":p[4],"place":p[12],"distance_km":round(dist)})
    return events
def earthquakes(cfg):
    como=cfg["places"]["como"]; eq=cfg["earthquakes"]
    q=urllib.parse.urlencode({"format":"text","orderby":"time","limit":200,
      "minlatitude":como["lat"]-3,"maxlatitude":como["lat"]+3,
      "minlongitude":como["lon"]-4,"maxlongitude":como["lon"]+4,"minmagnitude":eq["min_magnitude"]})
    req=urllib.request.Request("https://webservices.ingv.it/fdsnws/event/1/query?"+q,
                               headers={"User-Agent":"Lario-Wall/1.0 (uso domestico)"})
    with urllib.request.urlopen(req,timeout=20) as r: text=r.read().decode("utf-8","replace")
    return {"events":parse_ingv(text,como,eq["min_magnitude"],eq["radius_km"])[:5],
            "min_magnitude":eq["min_magnitude"],"radius_km":eq["radius_km"]}
def pihole(cfg):
    host=cfg["pihole"].get("host","").strip(); password=cfg["pihole"].get("app_password","")
    if not host or not password: return {"configured":False}
    base=host if host.startswith("http") else "http://"+host
    req=urllib.request.Request(base+"/api/auth",data=json.dumps({"password":password}).encode(),
        headers={"Content-Type":"application/json"},method="POST")
    with urllib.request.urlopen(req,timeout=10) as r: auth=json.loads(r.read())
    sid=auth.get("session",{}).get("sid")
    req=urllib.request.Request(base+"/api/stats/summary",headers={"sid":sid or ""})
    with urllib.request.urlopen(req,timeout=10) as r: summary=json.loads(r.read())
    return {"configured":True,"summary":summary}
def traffic(cfg):
    key=cfg["tomtom"].get("api_key","")
    if not key: return {"configured":False}
    t=cfg["tomtom"]
    url=("https://api.tomtom.com/routing/1/calculateRoute/%s,%s:%s,%s/json?traffic=true&key=%s"
         %(t["from_lat"],t["from_lon"],t["to_lat"],t["to_lon"],urllib.parse.quote(key)))
    raw=fetch_json(url)
    s=raw["routes"][0]["summary"]
    return {"configured":True,"minutes":round(s["travelTimeInSeconds"]/60),
            "delay_minutes":round(s.get("trafficDelayInSeconds",0)/60),"km":round(s["lengthInMeters"]/1000,1)}
