# Lario-Wall

Schermo ambiente per la saletta: un vecchio monitor (anche VGA 4:3/5:4: il layout si adatta alla risoluzione) collegato a un Raspberry Pi 3 B+
mostra, in rotazione lenta e con caratteri grandi leggibili da lontano, informazioni
su Como, il lago, la rete di casa e il Raspberry stesso. Niente foto, niente notizie, niente notifiche.

Stessa impostazione di Dashboard-RPi: un piccolo server Python (solo libreria
standard) sul Raspberry e una pagina HTML/CSS/JavaScript a tutto schermo in
Chromium kiosk. Il codice sta su GitHub; configurazione, dati locali e segreti
restano solo sul Raspberry e non vengono mai pubblicati.

## Regola sulle fonti

Solo fonti ufficiali o misure fatte in casa. Niente feed non ufficiali e niente
scraping fragile: se un dato non ha una fonte seria e stabile, non va sullo
schermo. Ogni vista dichiara fonte e ora dell'ultimo aggiornamento; se una fonte
non risponde, la vista lo dice in parole semplici e segnala i dati salvati come
tali, senza spacciarli per freschi.

## Moduli

Ogni modulo si attiva e disattiva dalla pagina di configurazione (pulsante ⚙
in alto a destra, oppure tasto destro del mouse non serve: basta il mouse).
Un modulo disattivato non viene proprio interrogato.

Attivi di default:

- **Como ora** — orologio, data, meteo attuale e prossimi giorni.
  Fonte: [Open-Meteo](https://open-meteo.com/), modelli meteo europei.
- **Aria, pollini e UV** — indice europeo AQI, PM2.5, PM10, ozono, UV, pollini.
  Fonte: Open-Meteo / CAMS Copernicus.
- **Livello del lago di Como** — centimetri sullo zero idrometrico di
  Valmadrera Malgrate e tendenza nelle 24 ore.
  Fonte: [open data ARPA Lombardia / Regione Lombardia](https://www.dati.lombardia.it/),
  dataset «Dati sensori meteo», sensore 8386.
- **Meteo del fine settimana** — Como e Sondrio (Valtellina), 7 giorni.
  Fonte: Open-Meteo.
- **Sole e festività** — Alba e Tramonto in due quadranti grandi, durata
  del giorno, mezzogiorno solare, crepuscolo civile serale, UV massimo
  di oggi, prossimo equinozio o solstizio con conto alla rovescia e
  prossime festività italiane con patroni Sant'Abbondio (31 agosto) e
  Sant'Ambrogio (7 dicembre). Calcoli locali sul Raspberry; solo l'UV
  massimo viene da Open-Meteo, senza chiave, e se la fonte non risponde
  la pagina resta con i dati del Sole. Niente Luna qui: sta in Cielo.
- **Cielo di stasera** — Luna con fase, illuminazione, età e orari di sorgere
  e calare, pianeti visibili dopo il tramonto con direzione indicativa,
  prossimo sciame di stelle cadenti e prossimo passaggio visibile della
  Stazione Spaziale (ISS) sopra Como. Calcoli locali sul Raspberry; dati
  orbitali ISS gratuiti CelesTrak, nessuna chiave. Nessun collegamento
  esterno in vista.
- **Stelle sopra Como** — mappa circolare del cielo calcolata in locale
  per Como, data e ora: costellazioni con nomi grandi, Luna e pianeti,
  Est a sinistra e Ovest a destra come guardando in su. Sempre scura,
  nessuna rete e nessuna chiave; catalogo compatto di stelle brillanti
  con selezione manuale, precisione da dashboard. Separata da Cielo:
  li' i dati di stasera, qui la mappa da guardare.
- **Puntino connessione** in basso a destra, accanto ai puntini delle pagine: verde se online, rosso se offline, su tutte le viste:
  controllo vero della connessione ogni 30 secondi.
- **Terremoti INGV** — solo eventi sopra la magnitudo scelta (default 2.5)
  entro 300 km da Como, con distanza.
  Fonte: [INGV, servizio ufficiale FDSN](https://webservices.ingv.it/).
- **Raspberry** — come sta il Pi sempre acceso, in nove carte: rete collegata
  (SSID e segnale dBm se Wi-Fi, cavo Ethernet se via cavo) con indirizzo IP,
  temperatura, alimentazione (cali di tensione e rallentamento/throttling
  letti da `vcgencmd get_throttled`, ora e dall'accensione), frequenza e
  carico del processore, memoria libera, spazio libero sulla microSD,
  da quanto è acceso, sistema (nome, numero, codename e bit, es.
  Debian 12 Bookworm · 64 bit) e latenza verso il router. Solo misure
  locali del Raspberry; si attiva e disattiva dalla configurazione come
  gli altri moduli e sta in rotazione al posto della vecchia pagina
  Casa e rete (chi l'aveva spenta ritrova spenta anche questa).
- **Consumi** — energia stimata dall'ultimo avvio: tempo di accensione
  del Raspberry, potenza stimata del Raspberry (default 3,5 W) e del
  monitor (default 37 W per l'Acer X193W), entrambe modificabili in
  Configurazione e chiamate allo stesso modo, totale 40,5 W, kWh di
  sessione separati per Raspberry, monitor e totale (ore × W ÷ 1000,
  monitor calcolato per le stesse ore del Raspberry) e proiezioni a
  1, 30 e 365 giorni. Solo kWh, niente prezzo dell'energia: è una
  stima, non una misura, e dopo un riavvio riparte dall'ultimo avvio.
- **LAN** — dispositivi attivi sulla rete di casa (scansione del Raspberry).

Spenti di default, fuori dalla rotazione finché non li attivi tu:

- **Pi-hole** — statistiche del Pi-hole locale via API. Richiede host e
  password applicativa salvati solo sul Raspberry.
- **Traffico TomTom** — tempo di percorrenza Cerro Maggiore → Como col traffico.
  Richiede la chiave TomTom salvata solo sul Raspberry.

Lo speed test non è incluso: non esiste un metodo affidabile senza chiave e
con la sola libreria standard, e farlo in continuo falserebbe le misure di
latenza. Latenza, jitter, pacchetti persi e DNS danno già il quadro della linea.

## Configurazione

Dalla pagina ⚙: avvio automatico on/off (acceso di default: al login
sul desktop, anche dopo un salto di corrente, Chromium kiosk si riapre
da solo tramite un supervisore leggero che aspetta il backend locale,
rilancia Chromium se cade con un tetto anti-loop, non lo apre mai prima che il backend locale risponda e lo rilancia anche se il backend cade lasciando una pagina bianca; resta sul desktop
se l'uscita è intenzionale; spento, al login resta il desktop e
installazione/aggiornamenti non lo riaccendono), moduli singoli on/off,
sfondo (Automatico / E-ink grigio / Nero, mai bianco luminoso), secondi
per vista, luminosità, attenuazione serale, standby notturno con
risveglio a mouse o tasto, potenze stimate di Raspberry e monitor per
la pagina Consumi, magnitudo minima terremoti e versione installata.
Le modifiche si salvano subito in `config.json` sul
Raspberry, con una lista chiusa di impostazioni consentite: chiavi e password
non passano mai dalla pagina e non vengono mai mostrate.

Il server ascolta solo su `127.0.0.1`: la configurazione si fa dal Raspberry
con tastiera e mouse temporanei. Non è raggiungibile dalla rete di casa, di
proposito: niente PIN da gestire e nessuna superficie esposta.

## Installazione e aggiornamento

Vedi **INSTALLAZIONE.txt**: requisiti, installazione di base (aggiornamento del
sistema, git, Python, Chromium), primo avvio, configurazione, attivazione
futura di Pi-hole e TomTom, aggiornamento che preserva configurazione e dati,
controllo di salute e risoluzione dei problemi. Gli script si lanciano con
`bash scripts/install.sh` (e `bash scripts/update.sh`): la pubblicazione su
GitHub non conserva il permesso di esecuzione, e la forma con `bash` davanti
funziona sempre.

## Privacy

Indirizzi e nomi dei dispositivi di casa, chiavi e password restano sul
Raspberry in `config.json` e `data/`, esclusi da Git. Nel repository pubblico
c'è solo il codice, con coordinate generiche di Como centro.


## Verifiche, versione, uscita

Nella pagina di configurazione (ingranaggio, solo mouse): sezione
**Verifiche delle fonti** con richiesta fresca per ogni fonte e
risposta in parole semplici; sezione **Versione e aggiornamenti** con
versione installata, controllo su GitHub e pulsante **Aggiorna ora**
che aggiorna senza chiudere la dashboard; pulsante **Esci al
desktop** per uscire dal kiosk senza tastiera. L'uscita intenzionale
non viene rilanciata dal supervisore di avvio automatico: per rientrare
si usa il collegamento Lario-Wall sul desktop.

## Webcam del lago

Modulo **Webcam del lago** con scatti Valtline Webcam aggiornati ogni
pochi minuti nelle ore di luce: niente video, poca banda. Nella
configurazione si selezionano le singole webcam (Como da Brunate, Sala
Comacina, Lenno, Tremezzo, Varenna, Bellano, Colico, Domaso); ognuna
selezionata entra in rotazione con la sua vista, nome e fonte.

La pagina **LAN** elenca i dispositivi attivi sulla rete di casa
(scansione attiva del Raspberry: ping parallelo + ARP, IP, nome, MAC).
I collegamenti a tutte le webcam sono in `WEBCAM.txt`; tutti i servizi esterni usati, con guida all'integrazione in altri siti, sono in `COLLEGAMENTI-ESTERNI.txt`.
