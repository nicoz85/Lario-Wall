import math
from datetime import date,datetime,timedelta,timezone
def easter(year):
    a=year%19;b=year//100;c=year%100;d=b//4;e=b%4;f=(b+8)//25;g=(b-f+1)//3
    h=(19*a+b-d-g+15)%30;i=c//4;k=c%4;l=(32+2*e+2*i-h-k)%7;m=(a+11*h+22*l)//451
    month=(h+l-7*m+114)//31;day=((h+l-7*m+114)%31)+1
    return date(year,month,day)
def holidays(year):
    e=easter(year)
    items=[(date(year,1,1),"Capodanno"),(date(year,1,6),"Epifania"),(e,"Pasqua"),
    (e+timedelta(days=1),"Lunedì dell'Angelo"),(date(year,4,25),"Festa della Liberazione"),
    (date(year,5,1),"Festa del Lavoro"),(date(year,6,2),"Festa della Repubblica"),
    (date(year,8,15),"Ferragosto"),(date(year,8,31),"Sant'Abbondio (patrono di Como)"),
    (date(year,11,1),"Tutti i Santi"),(date(year,12,7),"Sant'Ambrogio (patrono di Milano)"),
    (date(year,12,8),"Immacolata Concezione"),(date(year,12,25),"Natale"),(date(year,12,26),"Santo Stefano")]
    return sorted(items)
def next_holidays(today,count=3):
    out=[]
    for y in (today.year,today.year+1):
        for d,name in holidays(y):
            if d>=today: out.append({"date":d.isoformat(),"name":name,"days":(d-today).days})
    return out[:count]
def moon_phase(dt):
    # Synodic approximation from a known new moon (2000-01-06 18:14 UTC).
    known=datetime(2000,1,6,18,14,tzinfo=timezone.utc)
    age=((dt.astimezone(timezone.utc)-known).total_seconds()/86400)%29.53058867
    illum=(1-math.cos(2*math.pi*age/29.53058867))/2
    names=["Luna nuova","Falce crescente","Primo quarto","Gibbosa crescente","Luna piena","Gibbosa calante","Ultimo quarto","Falce calante"]
    idx=int(((age/29.53058867)*8)+0.5)%8
    return {"age_days":round(age,1),"illumination_percent":round(illum*100),"name":names[idx]}
def _sun_event_hours(day,lat,lon,tz_offset_hours,is_sunrise,zenith=90.833):
    # NOAA-style approximation; good to a few minutes at Como latitude.
    n=day.timetuple().tm_yday
    lng_hour=lon/15.0
    def calc(is_sunrise):
        t=n+((6-lng_hour)/24 if is_sunrise else (18-lng_hour)/24)
        m=(0.9856*t)-3.289
        l=m+1.916*math.sin(math.radians(m))+0.020*math.sin(math.radians(2*m))+282.634
        l%=360
        ra=math.degrees(math.atan(0.91764*math.tan(math.radians(l))))%360
        ra+=(math.floor(l/90)*90-math.floor(ra/90)*90); ra/=15
        sin_dec=0.39782*math.sin(math.radians(l)); cos_dec=math.cos(math.asin(sin_dec))
        cos_h=(math.cos(math.radians(zenith))-sin_dec*math.sin(math.radians(lat)))/(cos_dec*math.cos(math.radians(lat)))
        if cos_h>1 or cos_h<-1: return None
        h=(360-math.degrees(math.acos(cos_h))) if is_sunrise else math.degrees(math.acos(cos_h))
        h/=15
        local=h+ra-(0.06571*t)-6.622-lng_hour+tz_offset_hours
        return local%24
    return calc(is_sunrise)
def _fmt_hours(hours):
    if hours is None: return None
    total=int(round(hours*60))%1440
    return "%02d:%02d"%(total//60,total%60)
def sun_times(day,lat,lon,tz_offset_hours):
    return {"sunrise":_fmt_hours(_sun_event_hours(day,lat,lon,tz_offset_hours,True)),
            "sunset":_fmt_hours(_sun_event_hours(day,lat,lon,tz_offset_hours,False))}
def sun_day(day,lat,lon,tz_offset_hours):
    """Alba, tramonto, mezzogiorno solare, durata e crepuscolo civile."""
    rise=_sun_event_hours(day,lat,lon,tz_offset_hours,True)
    sett=_sun_event_hours(day,lat,lon,tz_offset_hours,False)
    # Crepuscolo civile serale: Sole 6 gradi sotto l'orizzonte (zenit 96).
    dusk=_sun_event_hours(day,lat,lon,tz_offset_hours,False,zenith=96.0)
    noon=(rise+sett)/2 if rise is not None and sett is not None else None
    length=None
    if rise is not None and sett is not None:
        minutes=int(round((sett-rise)*60))
        length="%d ore %02d minuti"%(minutes//60,minutes%60)
    return {"sunrise":_fmt_hours(rise),"sunset":_fmt_hours(sett),
            "solar_noon":_fmt_hours(noon),"day_length":length,
            "civil_dusk":_fmt_hours(dusk)}
def _sun_ecliptic_lon(dt):
    jd=dt.timestamp()/86400.0+2440587.5
    n=jd-2451545.0
    mean=(280.460+0.9856474*n)%360
    anomaly=math.radians((357.528+0.9856003*n)%360)
    return (mean+1.915*math.sin(anomaly)+0.020*math.sin(2*anomaly))%360
def next_season(today):
    """Prossimo equinozio/solstizio: longitudine eclittica del Sole
    che attraversa 0/90/180/270 gradi (calcolo locale approssimato)."""
    names={0:"Equinozio di primavera",90:"Solstizio d'estate",
           180:"Equinozio d'autunno",270:"Solstizio d'inverno"}
    start=datetime(today.year,today.month,today.day,tzinfo=timezone.utc)
    prev_lon=_sun_ecliptic_lon(start)
    for step in range(1,400):
        moment=start+timedelta(days=step)
        lon=_sun_ecliptic_lon(moment)
        for target,name in names.items():
            before=(prev_lon-target)%360
            after=(lon-target)%360
            if before>180 and after<180:  # attraversamento nel giorno
                lo,hi=moment-timedelta(days=1),moment
                for _ in range(24):
                    mid=lo+(hi-lo)/2
                    if (_sun_ecliptic_lon(mid)-target)%360>180: lo=mid
                    else: hi=mid
                found=hi.date()
                if found>=today:
                    return {"name":name,"date":found.isoformat(),
                            "days":(found-today).days}
        prev_lon=lon
    return None
