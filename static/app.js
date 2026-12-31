"use strict";
let state=null,views=[],index=0,timer=null,standbyUntil=0;
const $=id=>document.getElementById(id);
const esc=s=>String(s??"—").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const fmtTime=iso=>iso?new Date(iso).toLocaleTimeString("it-IT",{hour:"2-digit",minute:"2-digit"}):"—";
const fmtDay=iso=>new Date(iso+"T12:00:00").toLocaleDateString("it-IT",{weekday:"short",day:"numeric",month:"short"});
const itNum=(v,dec=1)=>v===null||v===undefined?"—":Number(v).toFixed(dec).replace(".",",");
function footer(name,m){
  const dots=views.map((v,i)=>i===index?"●":"○").join("");
  const stale=m&&m.stale?' <span class="warn">dati salvati, fonte non raggiungibile ora</span>':"";
  return `<div class="footer"><span>Fonte: ${esc(m?m.source:"")} · aggiornato ${fmtTime(m&&m.updated_at)}${stale}</span><span class="dots">${dots}</span></div>`;
}
function errorView(title,m){
  return `<div class="kicker">Lario-Wall</div><h1 class="view">${title}</h1>
  <p class="sub warn">${esc(m.error||"Dati non disponibili per ora.")}</p>${footer(title,m)}`;
}
const renderers={
 meteo(m){const d=m.data,now=new Date();
  return `<div class="kicker">Como · ${now.toLocaleDateString("it-IT",{weekday:"long",day:"numeric",month:"long"})}</div>
  <div class="clock">${now.toLocaleTimeString("it-IT",{hour:"2-digit",minute:"2-digit"})}</div>
  <p class="sub">${d.temp}° ${esc(d.label)} · percepita ${d.feels}° · vento ${d.wind_kmh} km/h, raffiche ${d.gusts_kmh}</p>
  <div class="grid">${d.days.slice(1,5).map(x=>`<div class="card"><div class="label">${fmtDay(x.date)}</div>
    <div class="value">${x.min}° / ${x.max}°</div><div class="note">${esc(x.label)} · pioggia ${x.rain_probability??"—"}%</div></div>`).join("")}</div>${footer("meteo",m)}`;},
 aria(m){const d=m.data,pollen=Object.entries(d.pollen||{});
  return `<div class="kicker">Aria a Como</div><h1 class="view">${esc(d.aqi_label)}</h1>
  <p class="sub">Indice europeo AQI ${d.aqi??"—"} · PM2.5 ${d.pm2_5??"—"} · PM10 ${d.pm10??"—"} µg/m³ · UV ${d.uv??"—"}</p>
  <div class="grid">${pollen.length?pollen.map(([k,v])=>`<div class="card"><div class="label">Polline ${esc(k)}</div><div class="value">${v}</div><div class="note">grani/m³</div></div>`).join(""):'<div class="card"><div class="note">Pollini non in stagione o non disponibili.</div></div>'}</div>${footer("aria",m)}`;},
 lago(m){const d=m.data,trend=d.trend_24h_cm;
  return `<div class="kicker">Lago di Como · ${esc(d.station)}</div><div class="big">${d.level_cm} cm</div>
  <p class="sub">sullo zero idrometrico${trend===null?"":` · ${trend>0?"sale":trend<0?"scende":"stabile"} ${Math.abs(trend)} cm in 24 ore`}</p>
  <p class="sub">Lettura delle ${fmtTime(d.reading_time_utc+"Z")}</p>${footer("lago",m)}`;},
 fine_settimana(m){const places=m.data.places;
  const rows=places[0].days.slice(0,7).map((day,i)=>`<tr><td>${fmtDay(day.date)}</td>${places.map(p=>{const x=p.days[i];return `<td>${x.min}°/${x.max}° ${esc(x.label)}</td>`;}).join("")}</tr>`).join("");
  return `<div class="kicker">Prossimi giorni</div><h1 class="view">Lago e Valtellina</h1>
  <table><tr><th></th>${places.map(p=>`<th>${esc(p.place)}</th>`).join("")}</tr>${rows}</table>${footer("fine_settimana",m)}`;},
 sole_luna(m){const d=m.data,sun=d.sun||{},uv=d.uv||{},season=d.season||{};
  const card=(label,value,note,cls="")=>`<div class="card ${cls}"><div class="label">${label}</div><div class="value">${value}</div><div class="note">${note}</div></div>`;
  const seasonDays=season.days===0?"oggi":season.days===1?"domani":`tra ${season.days} giorni`;
  return `<div class="kicker">Sole e festività · Como</div>
  <div class="grid sole-grid">
   ${card("Alba",esc(sun.sunrise||"—"),"il Sole sorge","sole-main")}
   ${card("Tramonto",esc(sun.sunset||"—"),"il Sole cala","sole-main")}
   ${card("Durata del giorno",esc(sun.day_length||"—"),"dall'alba al tramonto")}
   ${card("Mezzogiorno solare",esc(sun.solar_noon||"—"),"Sole più alto")}
   ${card("Crepuscolo",esc(sun.civil_dusk||"—"),"poi fa davvero buio")}
   ${card("UV massimo oggi",uv.uv_max===null||uv.uv_max===undefined?"—":itNum(uv.uv_max),esc(uv.uv_label||"fonte UV non disponibile"))}
   ${card("Prossima stagione",esc(season.name||"—"),season.date?`${fmtDay(season.date)} · ${seasonDays}`:"","sole-season")}
   <div class="card sole-holidays"><div class="label">Prossime festività</div>${(d.holidays||[]).map(h=>`<div class="note">${fmtDay(h.date)} — ${esc(h.name)}${h.days===0?" (oggi)":h.days===1?" (domani)":` (tra ${h.days} giorni)`}</div>`).join("")}</div>
  </div>${footer("sole_luna",m)}`;},
 cielo(m){const d=m.data,mo=d.moon,iss=d.iss,sh=d.shower;
  const frac=mo.fraction??0.5,waxing=frac<=0.5;
  const rx=Math.max(2,Math.abs(Math.cos(2*Math.PI*frac))*46);
  const sweepOuter=waxing?1:0;
  const sweepInner=(waxing?(frac<0.25?0:1):(frac<0.75?1:0));
  const moonSvg=`<svg class="moon" viewBox="0 0 100 100" aria-hidden="true"><circle cx="50" cy="50" r="46" class="moon-dark"/><path d="M50 4 A46 46 0 0 ${sweepOuter} 50 96 A${rx} 46 0 0 ${sweepInner} 50 4 Z" class="moon-lit"/></svg>`;
  const planets=d.planets&&d.planets.length
    ?d.planets.map(x=>`<div class="note"><strong>${esc(x.name)}</strong> a ${esc(x.direction)}, ${esc(x.height)}</div>`).join("")
    :'<div class="note">Nessun pianeta ben visibile dopo il tramonto.</div>';
  const issLine=!iss||!iss.available
    ?`<div class="note warn">${esc(iss&&iss.message||"Passaggi ISS non disponibili ora.")}</div>`
    :iss.time
      ?`<div class="value">${esc(iss.time)}</div><div class="note">${fmtDay(iss.date)} · verso ${esc(iss.direction)} · altezza max ${iss.max_altitude_deg}°${iss.stale?" · dati orbitali salvati":""}</div>`
      :`<div class="note">${esc(iss.message||"Nessun passaggio ben visibile nelle prossime notti.")}</div>`;
  return `<div class="kicker">Cielo di stasera · Como</div>
  <div class="grid cielo-grid">
   <div class="card cielo-moon">${moonSvg}<div>
     <div class="label">Luna</div><div class="value">${esc(mo.phase)}</div>
     <div class="note">${mo.illumination_percent}% illuminata · età ${itNum(mo.age_days)} giorni · sorge ${mo.rise||"—"} · cala ${mo.set||"—"}</div></div></div>
   <div class="card"><div class="label">Pianeti dopo il tramonto (${esc(d.planets_at||"")})</div>${planets}
     <div class="note muted">Direzioni indicative, precisione da dashboard.</div></div>
   <div class="card"><div class="label">Stelle cadenti</div><div class="value">${esc(sh.name)}</div>
     <div class="note">picco ${fmtDay(sh.peak)}${sh.days===0?" (stasera)":sh.days===1?" (domani)":` (tra ${sh.days} giorni)`}</div></div>
   <div class="card"><div class="label">Stazione Spaziale (ISS)</div>${issLine}</div>
  </div>${footer("cielo",m)}`;},
 stelle(m){const d=m.data;
  if(!d.available)return `<div class="kicker">Stelle sopra Como</div><h1 class="view">Mappa non disponibile</h1><p class="sub warn">${esc(d.message||"Riprovo da solo tra pochi minuti.")}</p>${footer("stelle",m)}`;
  const rings=[46,92,138].map(r=>`<circle cx="200" cy="200" r="${r}" class="stars-ring"/>`).join("");
  const lines=(d.lines||[]).map(([x1,y1,x2,y2])=>`<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" class="stars-line"/>`).join("");
  const dots=(d.stars||[]).map(x=>`<circle cx="${x.x}" cy="${x.y}" r="${x.r}" class="stars-star" opacity="${x.opacity}"/>`).join("");
  const labels=(d.labels||[]).map(l=>`<text x="${l.x}" y="${l.y}" class="stars-label">${esc(l.name)}</text>`).join("");
  const bodies=(d.bodies||[]).map(b=>`<circle cx="${b.x}" cy="${b.y}" r="${b.kind==="luna"?7:4.5}" class="stars-body-${esc(b.kind)}"/><text x="${b.label_x}" y="${b.label_y}" class="stars-body-label">${esc(b.name)}</text>`).join("");
  const c=d.cardinals||{};
  const card=(letter,pos)=>pos?`<text x="${pos[0]}" y="${pos[1]}" class="stars-cardinal">${letter}</text>`:"";
  const svg=`<svg class="stars-map" viewBox="0 0 400 400" aria-hidden="true"><circle cx="200" cy="200" r="186" class="stars-horizon"/>${rings}${lines}${dots}${labels}${bodies}${card("N",c.nord)}${card("S",c.sud)}${card("E",c.est)}${card("O",c.ovest)}</svg>`;
  const best=(d.best||[]).length
    ?d.best.map(b=>`<div class="note"><strong>${esc(b.name)}</strong> ${esc(b.where)}</div>`).join("")
    :'<div class="note">Nessuna costellazione ben alta in questo momento.</div>';
  return `<div class="stars-layout"><div class="stars-main">
    <div class="kicker">Stelle sopra Como · ${esc(d.date_label)} · ore ${esc(d.time_label)}</div>${svg}</div>
   <div class="stars-side"><div class="label">Si vedono meglio adesso</div>${best}
    <div class="note muted">${esc(d.light_note||"")}</div>
    <div class="note muted">Est a sinistra, Ovest a destra: come guardando in su.</div></div></div>
  ${footer("stelle",m)}`;},
 terremoti(m){const d=m.data;
  const body=d.events.length?d.events.map(e=>`<p class="sub">M ${e.magnitude} · ${esc(e.place)} · ${e.distance_km} km da Como · ${fmtTime(e.time_utc)}</p>`).join("")
    :`<p class="sub">Nessun terremoto di magnitudo ${d.min_magnitude} o più entro ${d.radius_km} km da Como negli ultimi eventi INGV.</p>`;
  return `<div class="kicker">Terremoti INGV</div><h1 class="view">Vicino a Como</h1>${body}${footer("terremoti",m)}`;},
 raspberry(m){const d=m.data,conn=d.connection||{},pow=d.power||{},mem=d.memory||{},disk=d.disk||{},os=d.os||{};
  const card=(label,value,note,cls="")=>`<div class="card"><div class="label">${label}</div><div class="value ${cls}">${value}</div><div class="note">${note}</div></div>`;
  const netNote=[d.ip||"IP non rilevato",
    conn.type==="wifi"?(d.signal_dbm!==null&&d.signal_dbm!==undefined?`segnale ${d.signal_dbm} dBm`:"Wi-Fi")
      :conn.type==="ethernet"?"cavo Ethernet":""].filter(Boolean).join(" · ");
  const up=d.uptime_seconds;
  const upValue=up===null||up===undefined?"—":up>=86400?`${Math.floor(up/86400)} ${Math.floor(up/86400)===1?"giorno":"giorni"}`
    :up>=3600?`${Math.floor(up/3600)} ${Math.floor(up/3600)===1?"ora":"ore"}`:`${Math.max(1,Math.floor(up/60))} minuti`;
  const upNote=up===null||up===undefined?"non rilevato":up>=86400?`${Math.floor(up%86400/3600)} ore`
    :up>=3600?`${Math.floor(up%3600/60)} minuti`:"appena acceso";
  const osValue=os.name?esc(os.name)+(os.version?" "+esc(os.version):""):"—";
  const osNote=[os.codename?esc(os.codename):"",os.bits?os.bits+" bit":""].filter(Boolean).join(" · ")||"sistema non rilevato";
  const memTotal=mem.total_mb?(mem.total_mb>=768?Math.round(mem.total_mb/1024):itNum(mem.total_mb/1024))+" GB":"—";
  return `<div class="kicker">Come sta il Pi sempre acceso</div><h1 class="view">Raspberry</h1>
  <div class="grid raspberry-grid">
   ${card("Rete",esc(conn.name||"non rilevata"),esc(netNote))}
   ${card("Temperatura",d.temp_c!==null&&d.temp_c!==undefined?itNum(d.temp_c)+" °C":"—",esc(d.temp_label||"non rilevata"))}
   ${card("Alimentazione",esc(pow.label||"Non rilevata"),esc(pow.note||""),pow.status==="ok"?"ok":"warn")}
   ${card("Processore",d.cpu_ghz?itNum(d.cpu_ghz,2)+" GHz":"—","carico "+itNum(d.load_1m,2))}
   ${card("Memoria",mem.available_mb!==undefined?mem.available_mb+" MB":"—",`liberi su ${memTotal}`)}
   ${card("MicroSD",disk.free_gb!==undefined?itNum(disk.free_gb)+" GB":"—",`liberi su ${disk.total_gb!==undefined?itNum(disk.total_gb,0):"—"} GB`)}
   ${card("Acceso da",upValue,upNote)}
   ${card("Sistema",osValue,osNote)}
   ${card("Router",d.router_ms!==null&&d.router_ms!==undefined?d.router_ms+" ms":"—",
     d.router_ms!==null&&d.router_ms!==undefined?"latenza locale":"router non raggiungibile")}
  </div>
  ${footer("raspberry",m)}`;},
 consumi(m){const d=m.data,up=d.uptime_seconds,hours=d.uptime_hours;
  const watts=v=>itNum(v,Number.isInteger(Number(v))?0:1);
  const kwh=v=>v===null||v===undefined?"—":itNum(v,Math.abs(v)<0.1?3:2);
  const proj=v=>itNum(v,3);
  const fmtHours=v=>v===null||v===undefined?"—":itNum(v,v<10?2:1);
  const plural=(n,one,many)=>`${n} ${n===1?one:many}`;
  const upText=up===null||up===undefined?"non rilevato":
    [Math.floor(up/86400)?plural(Math.floor(up/86400),"giorno","giorni"):"",
     Math.floor(up%86400/3600)?plural(Math.floor(up%86400/3600),"ora","ore"):"",
     plural(Math.floor(up%3600/60),"minuto","minuti")].filter(Boolean).join(" · ");
  const powerCard=(x,note,cls="")=>`<div class="consumi-power ${cls}"><div class="label">Potenza stimata</div>
    <div class="consumi-device">${esc(x.name)}</div><div class="consumi-watts">${watts(x.watts)} <span>W</span></div>
    <div class="note">${note}</div></div>`;
  const sessionCard=(x,cls="")=>`<div class="card consumi-session ${cls}"><div class="label">${esc(x.name)}</div>
    <div class="consumi-name">Consumo sessione</div><div class="consumi-kwh">${kwh(x.session_kwh)} <span>kWh</span></div>
    <div class="note">${watts(x.watts)} W × ${fmtHours(hours)} h ÷ 1000</div></div>`;
  const row=(x,strong=false)=>`<tr><td>${strong?"<strong>":""}${esc(x.name==="Lario-Wall completa"?"Totale":x.name.split(" ")[0])} · ${watts(x.watts)} W${strong?"</strong>":""}</td>
    <td>${strong?"<strong>":""}${proj(x.projections_kwh.day)}${strong?"</strong>":""}</td>
    <td>${strong?"<strong>":""}${proj(x.projections_kwh.days_30)}${strong?"</strong>":""}</td>
    <td>${strong?"<strong>":""}${proj(x.projections_kwh.days_365)}${strong?"</strong>":""}</td></tr>`;
  return `<div class="kicker">Energia stimata · dall'ultimo avvio</div><h1 class="view consumi-title">Consumi</h1>
  <div class="consumi-uptime"><div><div class="label">Raspberry acceso da</div><div class="consumi-uptime-value">${upText}</div></div>
    <div class="note">${hours===null||hours===undefined?"ore non rilevate":fmtHours(hours)+" ore di accensione"}</div></div>
  <div class="consumi-powers">
    ${powerCard(d.raspberry,"modificabile in Configurazione")}
    ${powerCard(d.monitor,"modificabile in Configurazione")}
    ${powerCard(d.total,`${watts(d.raspberry.watts)} W + ${watts(d.monitor.watts)} W`,"consumi-total")}
  </div>
  <div class="grid consumi-grid">
    ${sessionCard(d.raspberry)}${sessionCard(d.monitor)}${sessionCard(d.total,"consumi-total")}
  </div>
  <div class="consumi-projections"><h2>Se resta sempre acceso <span>· proiezioni in kWh</span></h2>
    <table><tr><th></th><th>1 giorno</th><th>30 giorni</th><th>365 giorni</th></tr>
    ${row(d.raspberry)}${row(d.monitor)}${row(d.total,true)}</table></div>
  <p class="consumi-note">Potenze stimate modificabili in Configurazione · stima, non misura</p>
  ${footer("consumi",m)}`;},
 lan(m){const d=m.data,devs=d.devices;
  const chips=devs.map(x=>{
    const last=x.ip.split(".").pop();
    const label="."+last;
    const cls="lan-chip";
    return `<span class="${cls}" title="${esc(x.ip)}">${label}</span>`;}).join("");
  const fs=devs.length<=12?30:devs.length<=24?24:devs.length<=40?19:15;
  return `<div class="kicker">Rete di casa</div>
  <div class="lan-layout">
    <div class="lan-summary">
      <div class="lan-count">${devs.length}</div>
      <div class="lan-count-label">dispositivi attivi</div>
      <div class="lan-facts">
        <div><span>Rete</span><strong>${esc(d.subnet||"—")}</strong></div>
        <div><span>Router</span><strong>${esc(d.gateway||"—")}</strong></div>
        <div><span>Server DHCP</span><strong>${esc(d.dhcp||"non rilevato")}</strong></div>
        <div><span>Raspberry</span><strong>${esc(d.me||"—")}</strong></div>
        <div><span>DNS</span><strong>${esc((d.dns||[]).join(", ")||"—")}</strong></div>
        <div><span>Scansione</span><strong>ogni 10 minuti</strong></div>
      </div>
    </div>
    <div class="lan-devices">
      <div class="lan-devices-title">Indirizzi sulla rete <span>${esc((d.subnet||"").replace(".0/24",".x"))}</span></div>
      <div class="lan-chips" style="font-size:${fs}px">${chips}</div>
    </div>
  </div>
  ${footer("lan",m)}`;},
 pihole(m){const d=m.data;
  if(!d.configured)return `<div class="kicker">Pi-hole</div><h1 class="view">Non configurato</h1><p class="sub">Modulo attivo ma senza password applicativa sul Raspberry: nessuna richiesta viene fatta. Vedi INSTALLAZIONE.txt.</p>${footer("pihole",m)}`;
  const s=d.summary||d;
  return `<div class="kicker">Pi-hole</div><h1 class="view">${s.queries?.percent_blocked??"—"}% bloccate</h1><p class="sub">su ${s.queries?.total??"—"} richieste DNS</p>${footer("pihole",m)}`;},
 traffico(m){const d=m.data;
  if(!d.configured)return `<div class="kicker">Traffico TomTom</div><h1 class="view">Non configurato</h1><p class="sub">Modulo attivo ma senza chiave sul Raspberry: nessuna richiesta viene fatta. Vedi INSTALLAZIONE.txt.</p>${footer("traffico",m)}`;
  return `<div class="kicker">Traffico TomTom · Cerro Maggiore → Como</div><div class="big">${d.minutes} min</div><p class="sub">${d.km} km · ritardo traffico ${d.delay_minutes} min</p>${footer("traffico",m)}`;}
};
const titles={meteo:"Como ora",aria:"Aria",lago:"Lago",fine_settimana:"Fine settimana",sole_luna:"Sole e festività",cielo:"Cielo di stasera",stelle:"Stelle sopra Como",terremoti:"Terremoti",raspberry:"Raspberry",consumi:"Consumi",lan:"LAN",pihole:"Pi-hole",traffico:"Traffico"};
function webcamView(m){
  const bust=Math.floor(Date.now()/120000);
  return `<div class="kicker">Webcam del lago · scatto aggiornato ogni pochi minuti</div>
  <h1 class="view cam-title">${esc(m.data.name)}</h1>
  <img class="cam" src="${esc(m.data.image_url)}?t=${bust}" alt="Scatto webcam ${esc(m.data.name)}">
  ${footer("webcam",m)}`;
}
function applyTheme(){
  const s=state.settings.display,h=new Date().getHours();
  const night=h>=22||h<7;
  document.body.classList.toggle("eink",s.theme==="eink"||(s.theme==="automatico"&&!night));
  document.body.style.filter=`brightness(${s.brightness_percent}%)`;
  const now=new Date(),mins=now.getHours()*60+now.getMinutes();
  const toMin=t=>{const[a,b]=t.split(":").map(Number);return a*60+b;};
  const inRange=(a,b)=>a<=b?mins>=a&&mins<b:mins>=a||mins<b;
  document.body.classList.toggle("dim",inRange(toMin(s.night_dim_start),toMin(s.night_dim_end)));
  const standby=inRange(toMin(s.standby_start),toMin(s.standby_end))&&Date.now()>standbyUntil;
  $("standby").hidden=!standby;
  $("standby-clock").textContent=now.toLocaleTimeString("it-IT",{hour:"2-digit",minute:"2-digit"});
}
function show(){
  if(!state)return; applyTheme();
  views=Object.keys(state.modules).filter(k=>k.startsWith("webcam_")||state.settings.modules[k]);
  if(!views.length){$("stage").innerHTML='<h1 class="view">Nessun modulo attivo</h1><p class="sub">Apri la configurazione con ⚙ e attiva almeno un modulo.</p>';return;}
  index%=views.length;const name=views[index],m=state.modules[name];document.body.dataset.view=name;document.body.classList.toggle("stars-view",name==="stelle");
  $("stage").innerHTML=(!m.data)?errorView(titles[name]||name,m):name.startsWith("webcam_")?webcamView(m):renderers[name](m);
}
function rotate(){index++;show();schedule();}
function schedule(){clearTimeout(timer);timer=setTimeout(rotate,(state?.settings.display.rotation_seconds||25)*1000);}
async function load(){
  try{state=await(await fetch("/api/state")).json();show();}
  catch(e){$("stage").innerHTML='<h1 class="view">Lario-Wall non risponde</h1><p class="sub warn">Il programma sul Raspberry non è raggiungibile: riprovo tra poco.</p>';}
}
async function save(payload){await fetch("/api/settings",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});await load();buildConfig();}
function buildConfig(){
  const s=state.settings;
  $("module-toggles").innerHTML=Object.entries(s.module_labels).map(([k,label])=>
    `<div class="toggle"><span>${esc(label)}</span><input type="checkbox" data-module="${k}" ${s.modules[k]?"checked":""}></div>`).join("");
  document.querySelectorAll("[data-module]").forEach(el=>el.onchange=()=>save({modules:{[el.dataset.module]:el.checked}}));
  $("webcam-toggles").innerHTML=Object.entries(s.webcam_labels||{}).map(([k,label])=>
    `<div class="toggle"><span>${esc(label)}</span><input type="checkbox" data-webcam="${k}" ${s.webcams&&s.webcams[k]?"checked":""}></div>`).join("");
  document.querySelectorAll("[data-webcam]").forEach(el=>el.onchange=()=>save({webcams:{[el.dataset.webcam]:el.checked}}));
  $("autostart").checked=!!(s.startup&&s.startup.autostart);
  $("autostart-state").textContent=s.startup&&s.startup.autostart
    ?"Acceso: dopo accensione o salto di corrente, al login sul desktop Lario-Wall si riapre da sola a tutto schermo. Se esci tu al desktop, resta sul desktop."
    :"Spento: al login resta il desktop e apri Lario-Wall dal collegamento. Gli aggiornamenti non lo riaccendono. La dashboard aperta ora non viene chiusa.";
  $("theme").value=s.display.theme;$("rotation").value=s.display.rotation_seconds;
  $("brightness").value=s.display.brightness_percent;
  $("brightness-value").textContent=s.display.brightness_percent+"%";
  $("dark-mode").checked=s.display.theme==="nero";$("dim-start").value=s.display.night_dim_start;
  $("standby-start").value=s.display.standby_start;$("standby-end").value=s.display.standby_end;
  $("quake-mag").value=s.earthquakes.min_magnitude;$("power-raspberry").value=s.power.raspberry_watts;$("power-monitor").value=s.power.monitor_watts;$("version").textContent=state.version;
  $("secret-state").textContent=`Pi-hole: ${s.pihole_configured?"configurato sul Raspberry":"non configurato"} · TomTom: ${s.tomtom_configured?"configurato sul Raspberry":"non configurato"} (valori mai mostrati)`;
  $("checks").innerHTML=Object.entries(s.module_labels).map(([k,label])=>
    `<div class="check"><span>${esc(label)}</span><span class="check-result muted" id="check-${k}"></span><button data-check="${k}">Verifica</button></div>`).join("");
  document.querySelectorAll("[data-check]").forEach(el=>el.onclick=async()=>{
    const out=$("check-"+el.dataset.check);out.textContent="verifico…";el.disabled=true;
    try{const r=await(await fetch("/api/check/"+el.dataset.check)).json();
      out.textContent=(r.ok?"✓ ":"✗ ")+r.message;out.classList.toggle("warn",!r.ok);}
    catch(e){out.textContent="✗ Verifica non riuscita: riprova.";out.classList.add("warn");}
    el.disabled=false;});
  fetch("/api/version").then(r=>r.json()).then(v=>{$("version").textContent=v.version;
    $("version-date").textContent=v.date?"del "+v.date:"";}).catch(()=>{});
}
$("update-check").onclick=async()=>{
  $("update-result").textContent="Controllo su GitHub…";$("update-now").hidden=true;
  try{const r=await(await fetch("/api/update-check")).json();
    $("update-result").textContent=r.message;$("update-now").hidden=!r.update_available;}
  catch(e){$("update-result").textContent="Controllo non riuscito: riprova tra qualche minuto.";}};
$("update-now").onclick=async()=>{
  $("update-now").disabled=true;$("update-result").textContent="Aggiornamento in corso: la dashboard si ricarica da sola…";
  const before=state.version;
  try{await fetch("/api/update",{method:"POST"});}catch(e){}
  const started=Date.now();
  const poll=setInterval(async()=>{
    try{const v=await(await fetch("/api/version")).json();
      if(v.version&&v.version!==before){clearInterval(poll);location.reload();}}catch(e){}
    if(Date.now()-started>90000){clearInterval(poll);
      $("update-result").textContent="Aggiornamento non confermato: esci al desktop e riapri Lario-Wall.";$("update-now").disabled=false;}
  },3000);};
$("exit-btn").onclick=async()=>{
  $("exit-btn").textContent="Uscita in corso…";
  try{await fetch("/api/exit",{method:"POST"});}catch(e){}};
$("config-btn").onclick=()=>{buildConfig();$("config").hidden=false;clearTimeout(timer);};
$("config-close").onclick=()=>{$("config").hidden=true;show();schedule();};
$("autostart").onchange=async e=>{
  const enabled=e.target.checked;e.target.disabled=true;
  try{const r=await(await fetch("/api/settings",{method:"POST",headers:{"Content-Type":"application/json"},
    body:JSON.stringify({startup:{autostart:enabled}})})).json();
    await load();buildConfig();
    if(r.message)$("autostart-state").textContent=r.message;}
  catch(err){$("autostart-state").textContent="Non sono riuscito a salvare l'avvio automatico: riprova.";}
  e.target.disabled=false;};
$("theme").onchange=e=>save({display:{theme:e.target.value}});
$("rotation").onchange=e=>save({display:{rotation_seconds:Number(e.target.value)}});
$("brightness").oninput=e=>{$("brightness-value").textContent=e.target.value+"%";
  document.body.style.filter=`brightness(${e.target.value}%)`;};
$("brightness").onchange=e=>save({display:{brightness_percent:Number(e.target.value)}});
$("dark-mode").onchange=e=>save({display:{theme:e.target.checked?"nero":"automatico"}});
$("dim-start").onchange=e=>save({display:{night_dim_start:e.target.value}});
$("standby-start").onchange=e=>save({display:{standby_start:e.target.value}});
$("standby-end").onchange=e=>save({display:{standby_end:e.target.value}});
$("quake-mag").onchange=e=>save({earthquakes:{min_magnitude:Number(e.target.value)}});
$("power-raspberry").onchange=e=>save({power:{raspberry_watts:Number(e.target.value)}});
$("power-monitor").onchange=e=>save({power:{monitor_watts:Number(e.target.value)}});
document.addEventListener("keydown",e=>{standbyUntil=Date.now()+5*60000;if(e.key==="ArrowRight")rotate();if(e.key==="ArrowLeft"){index=(index-1+views.length)%views.length;show();schedule();}});
document.addEventListener("mousemove",()=>{standbyUntil=Date.now()+5*60000;applyTheme();});
if(location.pathname==="/config")setTimeout(()=>$("config-btn").click(),800);
load().then(schedule);setInterval(load,120000);setInterval(()=>{if(views[index]==="meteo")show();applyTheme();},20000);

async function loadOnline(){
  const el=$("online");if(!el)return;
  try{const r=await(await fetch("/api/online")).json();
    el.className="online "+(r.online?"is-online":"is-offline");
    el.title=r.online?"Connessione internet attiva":"Connessione internet non attiva";
    el.setAttribute("aria-label",el.title);}
  catch(e){el.className="online is-offline";el.title="Connessione internet non attiva";el.setAttribute("aria-label",el.title);}
}
window.addEventListener("online",loadOnline);
window.addEventListener("offline",loadOnline);
loadOnline();setInterval(loadOnline,30000);
