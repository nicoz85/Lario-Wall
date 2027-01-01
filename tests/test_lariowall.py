import copy,os,sys,unittest
from datetime import date,datetime,timezone
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import astro,network,sources
from app.config import DEFAULTS,apply_settings,public_config

class ConfigTests(unittest.TestCase):
    def test_tomtom_pihole_off_by_default(self):
        self.assertFalse(DEFAULTS["modules"]["traffico"])
        self.assertFalse(DEFAULTS["modules"]["pihole"])
    def test_whitelist_rejects_secrets_and_unknown(self):
        cfg=copy.deepcopy(DEFAULTS)
        applied=apply_settings(cfg,{"modules":{"meteo":False,"sconosciuto":True},
            "tomtom":{"api_key":"segreto"},"display":{"theme":"viola","rotation_seconds":9999}})
        self.assertEqual(applied,["modules.meteo"])
        self.assertFalse(cfg["modules"]["meteo"])
        self.assertEqual(cfg["tomtom"]["api_key"],"")
    def test_public_config_hides_secrets(self):
        cfg=copy.deepcopy(DEFAULTS);cfg["tomtom"]["api_key"]="abc";cfg["pihole"]["app_password"]="xyz"
        pub=public_config(cfg)
        self.assertNotIn("abc",str(pub));self.assertNotIn("xyz",str(pub))
        self.assertTrue(pub["tomtom_configured"])
    def test_valid_settings(self):
        cfg=copy.deepcopy(DEFAULTS)
        apply_settings(cfg,{"display":{"theme":"nero","rotation_seconds":40,"standby_start":"23:00"},
                            "earthquakes":{"min_magnitude":3.0}})
        self.assertEqual(cfg["display"]["theme"],"nero")
        self.assertEqual(cfg["earthquakes"]["min_magnitude"],3.0)
class AstroTests(unittest.TestCase):
    def test_easter(self):
        self.assertEqual(astro.easter(2026),date(2026,4,5))
        self.assertEqual(astro.easter(2027),date(2027,3,28))
    def test_patrons(self):
        names=[n for d,n in astro.holidays(2026)]
        self.assertTrue(any("Abbondio" in n for n in names))
        self.assertTrue(any("Ambrogio" in n for n in names))
    def test_moon(self):
        m=astro.moon_phase(datetime(2026,12,26,tzinfo=timezone.utc))
        self.assertTrue(0<=m["illumination_percent"]<=100)
    def test_sun(self):
        s=astro.sun_times(date(2026,12,26),45.8081,9.0852,1)
        self.assertTrue(s["sunrise"]<"09:00");self.assertTrue(s["sunset"]>"16:00")
    def test_sun_day_winter_como(self):
        d=astro.sun_day(date(2026,12,29),45.8081,9.0852,1)
        self.assertTrue(d["sunrise"]<d["solar_noon"]<d["sunset"]<d["civil_dusk"])
        self.assertIn("8 ore",d["day_length"])
    def test_next_season(self):
        season=astro.next_season(date(2026,12,29))
        self.assertEqual(season["name"],"Equinozio di primavera")
        self.assertTrue(season["date"].startswith("2027-03-"))
        self.assertGreater(season["days"],70)
    def test_sole_page_has_no_moon_cielo_has_age(self):
        root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        js=open(os.path.join(root,"static/app.js"),encoding="utf-8").read()
        sole=js[js.index(" sole_luna(m){"):js.index(" cielo(m){")]
        self.assertIn("Sole e festività",sole)
        self.assertNotIn("Luna",sole);self.assertNotIn("moon",sole)
        for marker in ("Alba","Tramonto","Durata del giorno","Mezzogiorno solare","Crepuscolo","UV massimo oggi","Prossima stagione","Prossime festività"):
            self.assertIn(marker,sole)
        cielo=js[js.index(" cielo(m){"):js.index(" stelle(m){")]
        self.assertIn("età",cielo);self.assertIn("age_days",cielo)
class ParserTests(unittest.TestCase):
    def test_ping(self):
        text="5 packets transmitted, 5 received, 0% packet loss, time 4005ms\nrtt min/avg/max/mdev = 1.0/2.5/4.0/0.9 ms"
        p=network.parse_ping(text);self.assertEqual(p["avg_ms"],2.5);self.assertEqual(p["loss_percent"],0)
    def test_arp(self):
        text="IP address HW type Flags HW address Mask Device\n192.168.1.2 0x1 0x2 aa:bb:cc:dd:ee:ff * eth0\n192.168.1.3 0x1 0x0 00:00:00:00:00:00 * eth0"
        d=network.parse_arp(text);self.assertEqual(len(d),1);self.assertEqual(d[0]["ip"],"192.168.1.2")
    def test_wireless(self):
        text="Inter-| sta-|   Quality\n face | tus | link level noise\n wlan0: 0000   60.  -50.  -256"
        self.assertEqual(network.parse_wireless(text)["signal_dbm"],-50)
    def test_ingv(self):
        text="#EventID|Time|Latitude|Longitude|Depth/Km|Author|Catalog|Contributor|ContributorID|MagType|Magnitude|MagAuthor|EventLocationName|EventType\n1|2026-12-26T00:00:00|45.9|9.1|10|INGV|C|||ML|3.1||3 km N Como (CO)|earthquake\n2|2026-12-26T01:00:00|45.9|9.1|10|INGV|C|||ML|1.0||Como|earthquake"
        ev=sources.parse_ingv(text,{"lat":45.8081,"lon":9.0852},2.5,300)
        self.assertEqual(len(ev),1);self.assertEqual(ev[0]["magnitude"],3.1)
    def test_unconfigured_modules_do_not_fetch(self):
        cfg=copy.deepcopy(DEFAULTS)
        self.assertEqual(sources.traffic(cfg),{"configured":False})
        self.assertEqual(sources.pihole(cfg),{"configured":False})
class KioskTests(unittest.TestCase):
    def test_no_keyring_prompt(self):
        # Regressione: senza --password-store=basic Chromium chiede la
        # password del portachiavi GNOME al primo avvio kiosk.
        root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root,"scripts","kiosk.sh"),encoding="utf-8") as f:
            self.assertIn("--password-store=basic",f.read())
if __name__=="__main__": unittest.main()


class LayoutTests(unittest.TestCase):
    def test_weekend_places_como_sondrio_only(self):
        from app.config import DEFAULTS
        self.assertEqual(set(DEFAULTS["places"]), {"como", "valtellina"})
    def test_css_adapts_to_vga(self):
        css = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "style.css"), encoding="utf-8").read()
        self.assertIn("vmin", css)
        self.assertIn("max-aspect-ratio:3/2", css)

class VerificheTests(unittest.TestCase):
    def test_check_unconfigured_no_fetch(self):
        from app import server
        cfg=copy.deepcopy(DEFAULTS)
        ok,msg=server.check_source("pihole",cfg)
        self.assertFalse(ok);self.assertIn("non configurato",msg)
        ok,msg=server.check_source("traffico",cfg)
        self.assertFalse(ok);self.assertIn("non configurato",msg)
    def test_check_unknown_module(self):
        from app import server
        ok,msg=server.check_source("sconosciuto",copy.deepcopy(DEFAULTS))
        self.assertFalse(ok)
    def test_plain_error_no_codes(self):
        import urllib.error
        from app import server
        msg=server.plain_error(urllib.error.HTTPError("x",429,"",{},None))
        self.assertIn("limite",msg);self.assertNotIn("429",msg)
    def test_config_has_verifiche_version_exit(self):
        root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        html=open(os.path.join(root,"static","index.html"),encoding="utf-8").read()
        for marker in ("Verifiche delle fonti","Versione e aggiornamenti","Aggiorna ora","Esci al desktop"):
            self.assertIn(marker,html)

class WebcamTests(unittest.TestCase):
    def test_webcam_defaults_snapshots(self):
        from app.config import WEBCAMS
        self.assertTrue(DEFAULTS["modules"]["webcam"])
        selected=[k for k,v in DEFAULTS["webcams"].items() if v]
        self.assertEqual(selected,["como","sala-comacina","tremezzo"])
        self.assertEqual(len(WEBCAMS),8)
    def test_webcam_selection_whitelist(self):
        cfg=copy.deepcopy(DEFAULTS)
        applied=apply_settings(cfg,{"webcams":{"colico":True,"sconosciuta":True}})
        self.assertEqual(applied,["webcams.colico"]);self.assertTrue(cfg["webcams"]["colico"])
    def test_webcam_views_in_state(self):
        from app import server
        cfg=copy.deepcopy(DEFAULTS)
        for k in cfg["modules"]:
            if k!="webcam": cfg["modules"][k]=False
        out=server.module_state(cfg)
        self.assertEqual(sorted(out),["webcam_como","webcam_sala-comacina","webcam_tremezzo"])
        self.assertIn("/api/webcam/como/latest",out["webcam_como"]["data"]["image_url"])

class LanTests(unittest.TestCase):
    def test_lan_module_default_on(self):
        self.assertTrue(DEFAULTS["modules"]["lan"])
    def test_scan_lan_shape(self):
        from app import network
        d=network.scan_lan()
        self.assertIn("devices",d);self.assertIn("subnet",d)
        for dev in d["devices"]:
            self.assertIn("ip",dev);self.assertIn("mac",dev);self.assertIn("name",dev)

class RendererTests(unittest.TestCase):
    def test_all_renderers_present(self):
        js=open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),"static/app.js")).read()
        for name in ["meteo","aria","lago","fine_settimana","sole_luna","cielo","terremoti","raspberry","lan","pihole","traffico"]:
            self.assertIn(name+"(m){",js)
        lan=js[js.index(" lan(m){"):js.index(" pihole(m){")]
        self.assertNotIn("s.queries",lan)
        self.assertIn('footer("lan",m)',lan)

class CieloTests(unittest.TestCase):
    def test_cielo_default_on_and_whitelist(self):
        self.assertTrue(DEFAULTS["modules"]["cielo"])
        cfg=copy.deepcopy(DEFAULTS)
        applied=apply_settings(cfg,{"modules":{"cielo":False}})
        self.assertEqual(applied,["modules.cielo"]);self.assertFalse(cfg["modules"]["cielo"])
    def test_moon_full_known_date(self):
        from app import sky
        m=sky.moon(datetime(2024,1,25,17,54,tzinfo=timezone.utc))
        self.assertGreater(m["illumination_percent"],95)
    def test_next_shower(self):
        from app import sky
        sh=sky.next_shower(date(2026,12,26))
        self.assertEqual(sh["name"],"Quadrantidi");self.assertEqual(sh["days"],8)
    def test_planets_smoke(self):
        from app import sky
        for pl in sky.planets(datetime(2026,12,26,17,0,tzinfo=timezone.utc)):
            self.assertIn(pl["direction"],sky.DIRS)
            self.assertIn(pl["height"],("basso","alto"))
    def test_parse_tle_fixture(self):
        from app import sky
        tle=sky.parse_tle("ISS (ZARYA)\n"
          "1 25544U 98067A   26360.50000000  .00016717  00000-0  10270-3 0  9000\n"
          "2 25544  51.6400 208.9163 0006703  69.9862  25.2906 15.49560532    10\n")
        self.assertAlmostEqual(tle["inclination"],51.64,places=2)
        self.assertAlmostEqual(tle["mean_motion"],15.49560532,places=5)
    def test_cielo_view_no_external_links(self):
        js=open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),"static/app.js")).read()
        cielo=js[js.index(" cielo(m){"):js.index(" terremoti(m){")]
        self.assertNotIn("http://",cielo);self.assertNotIn("https://",cielo)
        self.assertIn('footer("cielo",m)',cielo)

class StelleOnlineReteTests(unittest.TestCase):
    def test_stelle_default_on_and_whitelist(self):
        self.assertTrue(DEFAULTS["modules"]["stelle"])
        cfg=copy.deepcopy(DEFAULTS)
        applied=apply_settings(cfg,{"modules":{"stelle":False}})
        self.assertEqual(applied,["modules.stelle"]);self.assertFalse(cfg["modules"]["stelle"])
    def test_star_map_winter_evening(self):
        from app.stars import star_map
        from zoneinfo import ZoneInfo
        d=star_map(datetime(2026,12,27,21,30,tzinfo=ZoneInfo("Europe/Rome")))
        self.assertTrue(d["available"]);self.assertGreater(len(d["stars"]),80)
        names=[l["name"] for l in d["labels"]]
        self.assertIn("Orione",names);self.assertIn("Cassiopea",names)
        # Est a sinistra, Ovest a destra (cielo guardato dal basso).
        self.assertLess(d["cardinals"]["est"][0],200)
        self.assertGreater(d["cardinals"]["ovest"][0],200)
        self.assertNotIn("HYG",d["source"])
    def test_stelle_check_local(self):
        from app.server import check_source
        ok,msg=check_source("stelle",copy.deepcopy(DEFAULTS))
        self.assertTrue(ok);self.assertIn("locale",msg)
    def test_online_service_cache(self):
        from app.connectivity import ConnectivityService
        calls=[]
        svc=ConnectivityService(probe=lambda: calls.append(1) or True)
        self.assertEqual(svc.online(),{"online":True})
        self.assertEqual(svc.online(),{"online":True})
        self.assertEqual(len(calls),1)
        down=ConnectivityService(probe=lambda: (_ for _ in ()).throw(OSError()))
        self.assertEqual(down.online(),{"online":False})
    def test_connection_name_shape(self):
        from app import network
        c=network.connection_name()
        self.assertIn(c["type"],("wifi","ethernet","sconosciuta"))
        self.assertTrue(c["name"])
    def test_frontend_online_and_stelle(self):
        root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        js=open(os.path.join(root,"static/app.js")).read()
        html=open(os.path.join(root,"static/index.html")).read()
        self.assertIn(" stelle(m){",js);self.assertIn('footer("stelle",m)',js)
        self.assertIn("/api/online",js);self.assertIn("30000",js)
        self.assertIn('id="online"',html);self.assertNotIn("ONLINE",js);self.assertIn("is-online",js);self.assertIn("is-offline",js)
        self.assertIn(" raspberry(m){",js)


class RaspberryTests(unittest.TestCase):
    def test_module_replaces_rete_and_toggle(self):
        self.assertTrue(DEFAULTS["modules"]["raspberry"])
        self.assertNotIn("rete",DEFAULTS["modules"])
        cfg=copy.deepcopy(DEFAULTS)
        applied=apply_settings(cfg,{"modules":{"raspberry":False,"rete":True}})
        self.assertEqual(applied,["modules.raspberry"])
        self.assertFalse(cfg["modules"]["raspberry"])
    def test_old_rete_toggle_migrates(self):
        import json,tempfile
        from app.config import load_config
        with tempfile.NamedTemporaryFile("w",suffix=".json",delete=False) as f:
            json.dump({"modules":{"rete":False}},f); path=f.name
        try:
            self.assertFalse(load_config(path)["modules"]["raspberry"])
        finally:
            os.unlink(path)
    def test_parse_throttled(self):
        from app import raspberry
        ok=raspberry.parse_throttled("throttled=0x0")
        self.assertEqual(ok["status"],"ok");self.assertEqual(ok["label"],"OK")
        self.assertIn("nessun calo",ok["note"])
        now=raspberry.parse_throttled("throttled=0x50005")
        self.assertEqual(now["status"],"problema")
        self.assertTrue(any("tensione" in x for x in now["now"]))
        past=raspberry.parse_throttled("throttled=0x10000")
        self.assertEqual(past["status"],"passato")
        self.assertIsNone(raspberry.parse_throttled("niente"))
    def test_parse_meminfo_and_os(self):
        from app import raspberry
        mem=raspberry.parse_meminfo("MemTotal:        948000 kB\nMemAvailable:    626688 kB\n")
        self.assertEqual(mem["available_mb"],612)
        osrel=raspberry.parse_os_release(
            'NAME="Debian GNU/Linux"\nVERSION_ID="12"\nVERSION_CODENAME=bookworm\n',
            machine="aarch64")
        self.assertEqual(osrel,{"name":"Debian","version":"12","codename":"Bookworm","bits":64})
        os32=raspberry.parse_os_release(
            'NAME="Debian GNU/Linux"\nVERSION_ID="11"\nVERSION_CODENAME=bullseye\n',
            machine="armv7l",bits=32)
        self.assertEqual(os32["bits"],32);self.assertEqual(os32["codename"],"Bullseye")
    def test_measure_shape(self):
        from app import raspberry
        d=raspberry.measure()
        for key in ("connection","ip","signal_dbm","temp_c","power","cpu_ghz",
                    "load_1m","memory","disk","uptime_seconds","os","router_ms"):
            self.assertIn(key,d)
        self.assertIn(d["connection"]["type"],("wifi","ethernet","sconosciuta"))
        if d["connection"]["type"]=="ethernet":
            self.assertIsNone(d["signal_dbm"])
    def test_raspberry_in_state_and_check(self):
        from app import server
        cfg=copy.deepcopy(DEFAULTS)
        for k in cfg["modules"]:
            if k!="raspberry": cfg["modules"][k]=False
        out=server.module_state(cfg)
        self.assertEqual(list(out),["raspberry"])
        self.assertIn("power",out["raspberry"]["data"])
        ok,msg=server.check_source("raspberry",cfg)
        self.assertIn("Raspberry:",msg);self.assertIn("alimentazione",msg)
    def test_frontend_raspberry_cards(self):
        root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        js=open(os.path.join(root,"static/app.js")).read()
        css=open(os.path.join(root,"static/style.css")).read()
        block=js[js.index(" raspberry(m){"):js.index(" lan(m){")]
        for marker in ("Come sta il Pi sempre acceso","Raspberry","Rete","Temperatura",
                       "Alimentazione","Processore","Memoria","MicroSD","Acceso da",
                       "Sistema","Router","cavo Ethernet",'footer("raspberry",m)'):
            self.assertIn(marker,block)
        self.assertNotIn("Casa e rete",js)
        self.assertIn('body[data-view="raspberry"] .grid.raspberry-grid',css)
        self.assertIn("repeat(3,minmax(0,1fr))",css)

class ConsumiTests(unittest.TestCase):
    def test_default_on_and_power_defaults(self):
        self.assertTrue(DEFAULTS["modules"]["consumi"])
        self.assertEqual(DEFAULTS["power"],{"raspberry_watts":3.5,"monitor_watts":37})
        pub=public_config(copy.deepcopy(DEFAULTS))
        self.assertEqual(pub["power"],{"raspberry_watts":3.5,"monitor_watts":37})
    def test_power_whitelist_validation(self):
        cfg=copy.deepcopy(DEFAULTS)
        applied=apply_settings(cfg,{"power":{"raspberry_watts":4.2,"monitor_watts":30,
                                              "sconosciuto":1}})
        self.assertEqual(applied,["power.raspberry_watts","power.monitor_watts"])
        self.assertEqual(cfg["power"],{"raspberry_watts":4.2,"monitor_watts":30.0})
        applied=apply_settings(cfg,{"power":{"raspberry_watts":-1,"monitor_watts":201}})
        self.assertEqual(applied,[])
        applied=apply_settings(cfg,{"power":{"raspberry_watts":True,"monitor_watts":"37"}})
        self.assertEqual(applied,[])
    def test_estimate_session_and_projections(self):
        from app import consumi
        d=consumi.estimate(copy.deepcopy(DEFAULTS),uptime=int(295.4*3600))
        self.assertEqual(d["uptime_hours"],295.4)
        self.assertEqual(d["raspberry"]["watts"],3.5)
        self.assertEqual(d["monitor"]["watts"],37)
        self.assertEqual(d["total"]["watts"],40.5)
        self.assertEqual(d["raspberry"]["session_kwh"],1.034)
        self.assertEqual(d["monitor"]["session_kwh"],10.93)
        self.assertEqual(d["total"]["session_kwh"],11.964)
        self.assertEqual(d["total"]["projections_kwh"],
                         {"day":0.972,"days_30":29.16,"days_365":354.78})
    def test_consumi_in_state_and_check(self):
        from app import server
        cfg=copy.deepcopy(DEFAULTS)
        for k in cfg["modules"]:
            if k!="consumi": cfg["modules"][k]=False
        out=server.module_state(cfg)
        self.assertEqual(list(out),["consumi"])
        self.assertIn("total",out["consumi"]["data"])
        ok,msg=server.check_source("consumi",cfg)
        self.assertTrue(ok);self.assertIn("potenza stimata totale 40,5 W",msg)
        self.assertIn("Stima, non misura",msg)
    def test_frontend_consumi_labels_and_config(self):
        root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        js=open(os.path.join(root,"static/app.js"),encoding="utf-8").read()
        html=open(os.path.join(root,"static/index.html"),encoding="utf-8").read()
        css=open(os.path.join(root,"static/style.css"),encoding="utf-8").read()
        block=js[js.index(" consumi(m){"):js.index(" lan(m){")]
        for marker in ("Energia stimata","Consumi","Raspberry acceso da",
                       "Potenza stimata","Consumo sessione","Se resta sempre acceso",
                       "1 giorno","30 giorni","365 giorni",
                       "stima, non misura",'footer("consumi",m)'):
            self.assertIn(marker,block)
        self.assertNotIn("Potenza impostata",block)
        self.assertNotIn("Potenza di targa",block)
        self.assertNotIn("€",block)
        for marker in ("Potenza stimata Raspberry (W)","Potenza stimata monitor (W)",
                       'id="power-raspberry"','id="power-monitor"'):
            self.assertIn(marker,html)
        self.assertIn('body[data-view="consumi"]',css)

class AutostartTests(unittest.TestCase):
    def test_default_on_public_and_whitelist(self):
        self.assertEqual(DEFAULTS["startup"],{"autostart":True})
        self.assertEqual(public_config(copy.deepcopy(DEFAULTS))["startup"],
                         {"autostart":True})
        cfg=copy.deepcopy(DEFAULTS)
        applied=apply_settings(cfg,{"startup":{"autostart":False,"altro":True}})
        self.assertEqual(applied,["startup.autostart"])
        self.assertFalse(cfg["startup"]["autostart"])
        applied=apply_settings(cfg,{"startup":{"autostart":"si"}})
        self.assertEqual(applied,[])
        self.assertFalse(cfg["startup"]["autostart"])
    def test_sync_on_off_creates_and_removes_xdg_file(self):
        import tempfile
        from app import autostart
        with tempfile.TemporaryDirectory() as home:
            status=autostart.sync_autostart(True,root="/home/pi/Lario-Wall",home=home)
            path=os.path.join(home,".config","autostart","lariowall.desktop")
            self.assertTrue(status["file_present"])
            self.assertTrue(os.path.isfile(path))
            text=open(path,encoding="utf-8").read()
            self.assertIn("Exec=/bin/bash /home/pi/Lario-Wall/scripts/autostart.sh",text)
            self.assertIn("X-GNOME-Autostart-Delay=5",text)
            # Riaccendere ripara/riscrive lo stesso file, senza duplicati.
            autostart.sync_autostart(True,root="/home/pi/Lario-Wall",home=home)
            self.assertEqual(os.listdir(os.path.dirname(path)),["lariowall.desktop"])
            status=autostart.sync_autostart(False,root="/home/pi/Lario-Wall",home=home)
            self.assertFalse(status["file_present"])
            self.assertFalse(os.path.exists(path))
            # Spegnere di nuovo non e' un errore.
            autostart.sync_autostart(False,root="/home/pi/Lario-Wall",home=home)
    def test_intentional_exit_flag(self):
        import tempfile
        from app import autostart
        with tempfile.TemporaryDirectory() as root:
            path=autostart.mark_intentional_exit(root=root)
            self.assertEqual(path,os.path.join(root,"data",".uscita-intenzionale"))
            self.assertTrue(os.path.isfile(path))
    def test_install_and_supervisor_respect_switch(self):
        root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        install=open(os.path.join(root,"scripts","install.sh"),encoding="utf-8").read()
        supervisor=open(os.path.join(root,"scripts","autostart.sh"),encoding="utf-8").read()
        shortcuts=open(os.path.join(root,"scripts","shortcuts.sh"),encoding="utf-8").read()
        server=open(os.path.join(root,"app","server.py"),encoding="utf-8").read()
        # Install/update: acceso crea, spento rimuove e non ricrea.
        self.assertIn('cfg.get("startup", {}).get("autostart", True)',install)
        self.assertIn('cat > "$HOME/.config/autostart/lariowall.desktop"',install)
        self.assertIn('rm -f "$HOME/.config/autostart/lariowall.desktop"',install)
        self.assertIn("scripts/autostart.sh",install)
        # Supervisore: health locale, tetto anti-loop, flag uscita, manual.
        for marker in ("--manual","/api/health",".uscita-intenzionale",
                       "5 volte in 10 minuti","autostart_enabled",
                       "scripts/kiosk.sh","lariowall-autostart.log"):
            self.assertIn(marker,supervisor)
        # Regressione schermata bianca: Chromium non deve aprirsi su un
        # backend muto e il supervisore deve accorgersi se cade dopo.
        kiosk=open(os.path.join(root,"scripts","kiosk.sh"),encoding="utf-8").read()
        for marker in ("health_ok","run_kiosk_with_watchdog",
                       "Controllo salute backend fallito",
                       "chiudo Chromium per rilanciarlo pulito"):
            self.assertIn(marker,supervisor)
        self.assertNotIn("provo comunque ad aprire Chromium",supervisor)
        self.assertIn("Never open Chromium before the local backend answers",kiosk)
        self.assertIn("scripts/autostart.sh --manual",shortcuts)
        self.assertIn("mark_intentional_exit",server)
        self.assertIn("sync_autostart(enabled)",server)
    def test_frontend_switch(self):
        root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        html=open(os.path.join(root,"static","index.html"),encoding="utf-8").read()
        js=open(os.path.join(root,"static","app.js"),encoding="utf-8").read()
        for marker in ("Avvio automatico",'id="autostart"','id="autostart-state"',
                       "salto di corrente","resta il desktop"):
            self.assertIn(marker,html)
        self.assertIn('startup:{autostart:enabled}',js)
        self.assertIn('$("autostart").checked',js)
