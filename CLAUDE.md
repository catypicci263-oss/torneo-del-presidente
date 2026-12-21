# Il Torneo del Presidente

Sito di giochi party multiplayer da telefono (il nome dell'app è **Il Torneo del Presidente**, non "Party Hub"). Un telefono fa da **host** (crea la stanza, sceglie la modalità, gira le ruote, controlla la partita e giudica le risposte; non gioca), gli altri sono **giocatori** ed entrano con un codice di 4 lettere, un link `?r=CODICE` o un QR. Lingua dell'interfaccia: italiano.

## Pubblicazione

- Sito: **https://catypicci263-oss.github.io/torneo-del-presidente/** (GitHub Pages dal ramo `main`, cartella principale; repository pubblico `catypicci263-oss/torneo-del-presidente`). Pubblicare = commit e push su `main`: il sito si aggiorna in 1–2 minuti.
- A ogni pubblicazione cambiare `VERSION` in `index.html` (chi ha la pagina vecchia salvata vede "aggiorna").
- Provato dal sito vero (21 dicembre): stanza creata, due giocatori entrati con PeerJS reale, una mano di Coco Rido.

## Architettura

- Tutto in un solo file: `index.html` (HTML + CSS + JS, niente build), più tre file accanto per la rete lenta (la sera del torneo Wi-Fi e 4G sono lenti):
  - `sw.js`: service worker che salva il sito sul telefono. Pagina: prima la rete (al massimo 4 s), poi la copia salvata; `vendor/`: prima la copia salvata; il resto (Google, PeerJS, Wikipedia) non lo tocca. Si registra solo da http(s) e non nei test automatici (`registerSW`, salta se `navigator.webdriver`).
  - `vendor/peerjs.min.js` (1.5.4) e `vendor/qrcode.js` (qrcode-generator 1.4.4), licenza MIT: si caricano da lì e solo se manca la cartella (file aperto da solo) dal CDN jsdelivr (`loadLib`). Nunito è **incorporato** nel file (variabile, solo latino); `vendor/nunito-latin.woff2` è la copia da cui è stato preso.
  - Icona da app (chiesta dall'utente per la schermata Home dell'iPhone): `apple-touch-icon.png` (180), `icon-192.png`, `icon-512.png`, `favicon-64.png`, `manifest.webmanifest` (nome breve "Torneo", a schermo intero); disegno in `tools/icon.svg` (scelto dall'utente il 21 dicembre: «TdP» oro lucido in 3D con corona e gemme, sfondo viola; usa il carattere Lilita One, che va caricato prima di disegnarla), PNG generati con Playwright + PIL. L'utente non voleva disegni piatti.
  - `VERSION` nel file: l'host la manda nella vista (`ver`); chi ha una pagina diversa vede "aggiorna" (`reloadFresh` svuota la cache e ricarica). **Cambiarla a ogni modifica pubblicata** e cambiare anche `CACHE` in `sw.js` se cambiano i file di `vendor/`.
- Multiplayer peer-to-peer con **PeerJS** (da `vendor/`, caricato solo quando si crea o si entra in una stanza con `needNet`; anche qrcode-generator si carica lì; server di segnalazione pubblico gratuito). **Server di appoggio (TURN)**: PeerJS usa già i suoi due pubblici (`PEER_ICE`); quelli di un account proprio vanno in `EXTRA_ICE` (`peerOpts`). Il giocatore aspetta 20 s prima di riprovare a collegarsi, Google 25 s (rete lenta). L'ID del peer host è `PREFIX + codice` (`PREFIX = 'partyhub-k7q2-'`).
- L'host è autorevole: tiene tutto lo stato in `H.S` (`players`, `order`, `kicked`, `game`, `mode`, `nTeams`, `teams`, `draw`, `drawn`, `settings`), lo salva in `localStorage` (`ph_host`, si può riprendere dopo un ricaricamento) e a ogni modifica chiama `commit()`, che manda a ogni giocatore la sua vista personale (`viewFor(pid)`).
- I giocatori mandano solo `{t:'join', pid, name}` e `{t:'act', a:{...}}`. Il `pid` sta in `sessionStorage` (`ph_pid`), così si riconnettono in automatico.
- Eventi via delega: attributi `data-act` sui bottoni → oggetto `ACT`; `data-chg` sui select → `H.S.settings[chiave]`.

## Modalità, ruota e squadre

- In lobby l'host sceglie **Tutti contro tutti** (`mode:'ffa'`) o **A squadre** (`mode:'teams'`, 2–4 squadre: Rossi, Blu, Gialli, Verdi).
- **Ruota** (`drawStart/drawNext/drawLanded/drawFinish/drawSkip`): in tutti contro tutti estrae l'ordine di gioco (diventa `S.order`: chi fa il giudice o sceglie per primo); a squadre gira una volta per giocatore e lo assegna a una squadra, sempre tra quelle con meno membri. L'ordine finale alterna le squadre.
- La ruota è sincronizzata: l'host manda `spin {from, to, dur, age}` e ogni telefono anima la stessa rotazione con la Web Animations API (`animateWheel`), riprendendo dal punto giusto anche dopo un nuovo render.
- **Ruota dei giochi** (`gameSpinStart`, `gameSpinLanded`, stato `S.gspin`): il gioco **non lo sceglie l'host**, lo estrae la ruota tra quelli del torneo non ancora fatti e giocabili col numero di giocatori connessi. L'host può solo rigirarla, regolare le impostazioni del gioco uscito e avviarlo. A fine partita c'è "Ruota del prossimo gioco".
- A squadre ognuno gioca dal suo telefono e **i punti dei membri si sommano** (`teamScore`, `standings`). Chi entra dopo la ruota va nella squadra più piccola; l'host può spostare un giocatore toccandolo.

## Personaggi (avatar)

Scelta dell'utente: **personaggi già pronti** (20, disegnati in SVG nello stile del sito: `AVATARS`, `avSvg`) più un **colore** tra i 12 di `PCOLORS`. Si scelgono **all'ingresso** (bottone "Il tuo personaggio" nella home) **e in lobby** (bottone "Cambia" sull'avatar grande); **durante le partite restano fissi** (l'host ignora i cambi se c'è `S.game`). Finestra `avPicker()` (un `.modal` fuori da `$app`, così gli aggiornamenti non la chiudono). La scelta sta sul telefono (`ph_av`, `ph_col`, `myAv`/`setMyAv`; la prima volta a caso) e viaggia con `{t:'join', av, col}` e `{t:'avatar', av, col}`; l'host accetta solo valori presenti in `AVATARS`/`PCOLORS`. Due giocatori possono avere lo stesso personaggio. I bot ne prendono uno libero (`freeAv`). `av(nome, colore, classe, plain)` trova il personaggio dal nome (`avOf`: i nomi in stanza sono unici; ai giocatori arriva la mappa `avs` nella vista); `plain` = solo iniziale, usato per le squadre. Test: `tests/test_avatar.py`.

## Torneo (scelte dell'utente)

- Stato `S.tour = {played, pts, log, champ, champion}` (`freshTour`). Ogni gioco del torneo esce **una volta sola** dalla ruota; quando sono usciti tutti (`tourComplete`) il torneo finisce.
- Punti torneo a fine gioco (`tourAward`, chiamato da `commit()` quando `game.phase === 'over'`): con N partecipanti il 1° prende N punti, il 2° N−1… l'ultimo 1. **A pari punti stessa posizione** (e stessi punti). A squadre la classifica è **per squadra** (id `T0`, `T1`…), con i punti di gioco sommati dei membri.
- Una partita interrotta (Lobby prima della fine) non conta e il gioco resta da fare.
- Dopo il primo gioco modalità e squadre restano bloccate fino a "Nuovo torneo".
- Se alla fine c'è un **pareggio in testa** → **spareggio** con La bomba di parole; lo spareggio non può finire in parità.

## La bomba di parole (`Bomb`, solo spareggio, `tiebreak:true`, non esce mai dalla ruota)

- Giocano solo i pareggiati; gli altri giocatori e l'host guardano senza intervenire.
- La bomba passa **a turno**: chi ce l'ha scrive una parola che **inizia** con 2 lettere date (es. AP, BE, SQ), sempre diverse. Parola inesistente, già usata o che non inizia così: rifiutata, **si può riprovare** finché c'è tempo. Tempo: 15 s al primo turno, −1 s a ogni turno, minimo 5 s. Se scade la bomba esplode: −1 vita. Vite scelte dall'host (1, 2 o 3, `settings.bombLives`). Vince l'ultimo con vite.
- A squadre: prima dello spareggio le squadre decidono e l'host imposta l'opzione: **tutti i membri** (la bomba passa alternando le squadre, vite di squadra) o **un campione** per squadra (scelto dall'host in `S.tour.champ`).
- Dizionario dentro il file (`<script type="text/plain" id="dict">`, ~110.000 parole, codifica front coding, decodificato solo dall'host da `dict()`): parole da **wordfreq** (dati CC BY-SA 4.0, Robyn Speer) filtrate col dizionario italiano Hunspell. Gli accenti non contano (`perche` = `perché`).

## Modalità prova (bot)

Dalla home "Prova con i bot" (o `index.html?prova`): un solo telefono fa host **e** giocatore, senza PeerJS. `TEST = {tab, bot}`; il giocatore locale parla con l'host tramite un collegamento finto in memoria (`startTest`, `playerOnMsg`). Nel Tabellone la casella la sceglie l'host anche per il bot di turno; il bot a volte tenta la fortuna; la risposta la giudica l'host. La barra `#tbar` passa tra "Il tuo telefono" e "Telefono host" (`renderHost`/`renderPlayer` disegnano solo la scheda attiva); un pallino rosso indica dove c'è da agire (`myTurn`, `hostTurn`). Nella bomba il bot scrive una parola valida, ma ogni tanto (15%) non la trova e la lascia esplodere. I bot sono giocatori con `bot:true` (`addBot`, max 11): ogni 300 ms `botTick` chiede a `botMove` cosa farebbero e agiscono dopo 2–10 s (entro il timer), tentando la fortuna a volte. In prova lo stato non si salva (`saveHost` non fa nulla).

## Modalità sviluppatore

Bottone "Modalità sviluppatore" in fondo alla home → password `admin` (`DEV_PASS`, nel file: tiene fuori i giocatori, non chi legge il codice; ricordata in `ph_dev`). Avvia la modalità prova con `TEST.dev = true` sulla scheda host: `devCard` elenca tutti i giochi, **anche la bomba** (lì giocano tutti), e `devpick` imposta `H.sel` saltando ruota e torneo; poi impostazioni e Avvia come al solito. Serve all'utente per provare ogni gioco e dire cosa cambiare.

## Scorrimento automatico

Dopo ogni render `hostFocus`/`playerFocus` calcolano una chiave di "cosa è successo" (`autoFocus`): se cambia, la pagina va da sola dove serve (`focusRange`, tiene conto della barra prova e del bottone fisso): ruota che gira, ruota ferma + bottone Avvia, squadre/ordine appena estratti; a ogni nuova schermata o fase di gioco si torna in cima. Richiesta dell'utente: non deve dover scorrere per vedere cosa succede.

## Tenta la fortuna

Impostazione comune `settings.luck` (0, 1, 3 o 99 = illimitato a partita). Il giocatore attiva l'interruttore prima di rispondere (`P.risk`, mandato come `risk:true`); l'host lo consuma con `useLuck`. Regola per gioco:
- Coco Rido: se la tua carta vince +2, se perde −1.
- Il Tabellone: giusta ×2, sbagliata perdi il doppio del valore.
- The Auction Game: entro il 25% del prezzo punti ×2, altrimenti −2.
- Dove siamo?: **diverso dagli altri** (scelta dell'utente): si tenta **una volta a partita**, **solo a inizio round** prima di muoversi (il bottone sparisce appena si cammina, `P.svMoved`), con un bottone che estrae subito: 50% **bonus** (si sa il continente nella zona Mondo, il paese in Europa, la regione in Italia), 50% **malus** (per tutto il round ci si può solo girare: niente frecce, clic o tastiera; se il panorama cambia torna al punto di partenza). Niente ×2 sui punti. Solo con Street View; si disattiva se `settings.luck` è 0.
- Che anno è?: **non c'è** (scelta dell'utente).

## Moduli gioco (`GAMES`)

Ogni gioco è un oggetto con: `name, icon, color, desc, min, ready, start(S), onAction(S,pid,a), view(S,pid), playerHTML(v), hostHTML(S), hostAction(S,a,d)` e, se servono, `onJoin, onLeave, onKick, tick(S)` (timer lato host), `patch(v)` (aggiorna la pagina senza ridisegnarla, per non chiudere la tastiera) e `mount(v)` (dopo il render, es. la mappa). Ogni vista mette `done:true` quando il giocatore ha già agito.

**Regola: i giocatori non vedono mai la risposta giusta mentre devono rispondere** (non deve nemmeno stare nella loro vista `view(S,pid)`); l'host la vede sempre (riquadro `.secret`).

- **Coco Rido** (`Coco`): stile Cards Against Humanity. Carte originali (NON copiare le ufficiali) ma **nello stesso tono del gioco vero, anzi più spinte**: sesso, droga, alcol, corpo, morte, religione, assurdo; poche cose italiane, soprattutto universali (scelte dell'utente: lo usa solo con i suoi amici adulti; la prima versione era "cringe"). Limiti: niente odio verso gruppi di persone, niente minori (nemmeno nelle carte bianche non sessuali, perché si combinano con le nere spinte). 133 carte nere (quarta versione, rifatte dopo il confronto con foto di carte vere di Coco Rido e con Cards Against Humanity), 395 bianche (quinta versione, accorciate). Come scriverle: nere = frasi innocenti, formali o banali (pubblicità, notizie, famiglia, chiesa) con dettagli precisi, perché lo sporco lo porta la bianca; lo spazio all'inizio, in mezzo o alla fine; circa 1 su 5 è una domanda senza spazio (la risposta va in fondo); niente bambini o scuola nelle situazioni. Bianche = corte come quelle vere (2–4 parole, media ~3), spesso allusive invece che spiegate, molti verbi all'infinito; non battute già fatte: fa ridere l'accostamento. **Carte a due spazi** (chieste dall'utente, come nel gioco vero; 16 carte): `cocoNeed(nera)` = numero di `___`. Chi gioca sceglie 2 carte in ordine (`P.picks`, azione `pcard`, numeri 1 e 2 sulle carte), la nera mostra "Gioca 2 carte"; il giocatore manda `cards:[...]`, `g.subs[pid]` e `reveal[i].cards` sono sempre array; le risposte si mostrano numerate (`wtext`). Le carte giocate escono dalla mano, che si riempie al round dopo. Giudice a rotazione secondo `S.order`, si vince a N punti (a squadre: punti della squadra).
- **Il Tabellone** (`Quiz`): quiz a categorie con valori 100–500, **a turni**. **Le categorie le sceglie l'host prima di iniziare** (da 3 a 6, `settings.quizSel` con i nomi, `quizCatsHTML`, azione `qcat`; Avvia disabilitato con meno di 3: `startError`). Difficoltà con scala fissa (l'utente si è lamentato di una 300 troppo facile): 100 la sanno quasi tutti, 200 un po' di cultura, 300 circa metà delle persone, 400 difficile, 500 la sanno in pochi. 36 categorie raggruppate (`g`, `QUIZ_GROUPS`): Cultura generale, Pop e Italia, Cinema, Rap italiano, YouTube Italia, Videogiochi, Divertenti e assurde. Le domande del Jeopardy vero (sito) non si possono usare: in inglese e protette. Se chi ha il turno sbaglia: perde i punti, la risposta la dice l'host e nessun altro prova; poi turno al successivo come il gioco a premi originale (NON c'è un pulsante per prenotarsi: è una scelta dell'utente). Domande in `QUIZ` (originali; si usano solo la domanda e la risposta giusta, la prima dopo la domanda). Il turno segue `S.order` (a squadre alterna le squadre): **la casella la tocca solo l'host** (scelta dell'utente, 21 dicembre): chi ha il turno dice a voce categoria e valore; i giocatori vedono il tabellone bloccato (`.board.locked`, nessun bottone) e l'host ignora un `pick` mandato da un giocatore; i bot non scelgono. Poi chi ha il turno dice la risposta a voce; gli altri vedono solo la domanda. L'host vede la risposta e preme Giusta (+valore) o Sbagliata (−valore), oppure Salta; poi il turno passa al giocatore successivo. Ai giocatori la risposta non viene mai mostrata: la dice l'host.
- **The Auction Game, Dove siamo?, Che anno è?** usano il motore comune `roundGame(cfg)`: round con stima di tutti, poi rivelazione e punti.
  - Asta: opere in `ARTS` (pubblico dominio, prezzi da Wikipedia), punti 3/2/1 per vicinanza + 2 entro il 10%. **In euro** (scelta dell'utente): `p` è il prezzo in euro intero (aggiudicazioni in dollari convertite a 0,86 €/$, arrotondate); l'offerta si scrive come cifra intera e i puntini delle migliaia compaiono mentre si scrive (`fmtNum`, `fmtEUR`; sotto il campo la cifra a parole, `eurWords`).
    Immagini dell'Asta incorporate nel file (vedi sotto); per le opere non incorporate resta la ricerca online (`resolveImages`).
  - **Dove siamo?** con **Google Street View** (scelte dell'utente): si parte in una strada e si **cammina liberamente** (si gira e si zooma; niente indirizzo né nomi delle strade; bottone "Al punto di partenza"), poi si mette il segnaposto sulla mappa incorporata. **Zona scelta dall'host** (`settings.geoZone`: `world`, `europe`, `italy`, `GEO_ZONES`), **round e tempo scelti dall'host** (`geoRounds`, `geoTimer` con `GEO_TIMER_OPTS` fino a 5 minuti). **Punti da 0 a 5000**: `geoPts(km, size) = 5000·e^(−10·km/size)` (5000 entro 25 m), `size` = diagonale della zona (mondo 14917 km, Europa 5600, Italia 1600). Fortuna: vedi sopra.
    - L'host prepara i round (`svPrepare`): punto a caso dentro un paese con copertura (`SV_COUNTRIES` → continente, pesati con √area; poligoni presi dalla mappa incorporata, `wmPolys`/`randIn`), poi `StreetViewService.getPanorama` (solo foto di Google, con strade collegate; raggio per zona) e scarta i doppioni, i luoghi troppo vicini e quelli finiti fuori zona. Paese con `countryAt`, continente con `contOf`, regione italiana con `itRegionAt` (confini ISTAT CC BY 4.0 da openpolis/geojson-italy, semplificati, blocco `<script type="text/plain" id="itregions">`).
    - Ai giocatori arriva solo `{sv, pano, heading, zone}` (niente coordinate né nomi). Il panorama è uno solo e resta tra un render e l'altro (`SV`, `svMount`, come `#mapbox`). Telefono: Street View grande, la mappa si apre dal basso (`.mapsheet`, "Apri la mappa"/"Torna alla strada", `P.mapOpen`); schermo largo: Street View a sinistra (`.svslot` è nello `STAGE`), mappa e Conferma a destra. Alla rivelazione: paese (o regione), mappa con tutti, link "Apri il punto in Google Maps".
    - **Chiave Google** in `GMAPS_KEY` dentro il file (scelta dell'utente; va limitata al dominio del sito nella console Google). Le API si caricano solo quando serve (`loadGoogle`); costo: Google dà 5.000 panorami gratis al mese (Dynamic Street View), poi a pagamento.
    - **"Come si gioca"** (`settings.geoMode`, scelto dall'host, chiesto dall'utente per la rete lenta): `sv` Street View oppure `photo` **foto dei luoghi** (Google non viene nemmeno chiamato, niente zona, niente avviso).
    - **Senza chiave o se Google non risponde/rifiuta la chiave** (`gm_authFailure`): si gioca con le foto incorporate di `PLACES` (versione di prima, zona sempre mondo, stessi punti 0–5000, niente fortuna) con un avviso.
    - Test: `tests/test_geo.py` con Google finto (`tests/fixtures/gmaps-mock.js`).
  - **Che anno è?** (fatto come il sito timeguessr.com indicato dall'utente, con nome e grafica nostri): in ogni round una foto storica; si indovina **l'anno** (cursore + frecce ◀ ▶, `setYear`) **e il luogo** (segnaposto sulla mappa incorporata). **5 round fissi** (`rounds: 5`), tempo a scelta dell'host (`timeTimer`), **niente tenta la fortuna** (`noLuck`). Punti identici al sito (letti dal suo codice): anno `yearPts` (0→5000, 1→4950, 2→4800, 3→4600, 4→4300, 5→3900, ≤7→3400, ≤10→2500, ≤15→2000, ≤20→1000, poi 0) + luogo `placePts` in metri (≤50 m 5000, poi a tratti lineari: 1 km 4980, 5 km 4900, 100 km 4500, 1000 km 3500, 2000 km 2500, 3000 km 1500, 6000 km 300, oltre 12) = max 10.000 a round. A tempo scaduto il telefono manda da solo l'anno sul cursore e il segnaposto se c'è (`autoSend`/`autoValue`; l'host aspetta 1,5 s in più); senza segnaposto il luogo vale 0. Foto in `PHOTOS` con `lat/lng/pl`; quelle scattate dallo spazio restano nell'elenco senza `lat` (per non spostare le chiavi delle immagini) e non escono: **ne restano 15**, servono altre foto.
  - Per Dove siamo? e Che anno è? `withPhotos` usa prima le foto incorporate; solo se non bastano cerca su Wikipedia (solo immagini libere). Si usano solo gli elementi che hanno una foto.
  - **Mappa del mondo incorporata** (niente Leaflet né tile online: CARTO ha cominciato a chiedere una chiave, "API key required"). Dati Natural Earth (pubblico dominio) nel blocco `<script type="text/plain" id="worldmap">` (~250 KB): confini 50m semplificati (227 paesi, precisione ~5 km), laghi principali, 243 città con nomi italiani; coordinate già proiettate (equirettangolare, `s` unità per grado). Disegnata in SVG da `wmBuild`; zoom con due dita, rotellina, doppio tocco e bottoni +/−/mondo (`wmGestures`, `wmZoomAt`, `wmClamp`); nomi di paesi e città senza sovrapposizioni ricalcolati a ogni movimento (`wmRender`). Interfaccia per i giochi: `mountMap(slot, map => …)` con `map.onTap`, `map.pin`, `map.line`, `map.fit`, `map.home`; l'elemento `#mapbox` è riusato tra un render e l'altro. I dati si rigenerano con `tools/worldmap-build.mjs` (istruzioni in cima al file).
  - **Immagini incorporate** nel blocco `<script type="text/plain" id="imgs">`: JSON `chiave → JPEG base64` (WebP ~300 px, per stare sotto ~1,4 MB: con 4,5 MB il visualizzatore dell’app su iPhone mostrava la pagina vuota) più `wt` (pagina Wikipedia per il link). Chiave neutra `a`/`g`/`p` + posizione in `ARTS`/`PLACES`/`PHOTOS` (`embKey`, `emb`): non contiene la risposta. Nella vista viaggia solo la chiave, ogni telefono prende l'immagine dal proprio file: funziona anche dove Wikipedia è bloccata (es. visualizzatore dell'app Claude). Incorporate: 31/38 opere, 40/42 luoghi, 20/20 foto. Le opere 23–37 sono le 15 economiche (da 39.500 a 854.000 €, prezzi e foto da Wikipedia/Commons); di queste mancano le immagini di Bagnanti a San Niccolò, Marie in giardino, Ritratto di giovane gentiluomo, Il re della foresta, God Speed! (Wikimedia ha bloccato i download per troppe richieste: per ora si caricano online). Wikimedia accetta solo miniature di misure standard (330, 960, 1280 px…). Il file pesa ~1,7 MB (con la mappa); gli originali JPEG più grandi non sono nel progetto.
- I nomi Jeopardy, GeoGuessr e TimeGuessr sono di giochi esistenti: nell'app si usano nomi originali.

## Design

Vedi `DESIGN.md`. In breve: stile "app party" giocoso (riferimento di cura: Gartic Phone), fondo viola con motivo di doodle, pannelli bianchi con contorno inchiostro spesso, bottoni "cicciotti" che si schiacciano, titoli in **Lilita One** (incorporato nel file in base64, funziona anche offline), testo in **Nunito** (incorporato anche lui). Icone solo SVG dal set `ICONS` via `I('nome')`, niente emoji.

## Adattamento al dispositivo

- **Telefono** (< 720 px): una colonna, bottone principale fisso in basso. È il layout di base: le regole per gli schermi più grandi stanno nei `@media` in fondo al CSS e non toccano il telefono.
- **Tablet / iPad verticale** (≥ 720 px): colonna più larga (820 px), testi più grandi, home e lobby dell'host su due colonne (`.split.home`, `.split.lobby`, scritte nel markup), carte di Coco su due colonne, Tabellone più grande.
- **Schermo largo / iPad orizzontale / PC** (≥ 1024 px, fino a 1220 px): nelle schermate di gioco l'immagine del round (foto, quadro, domanda, carta nera) sta a sinistra e ferma mentre si scorre, i comandi a destra; il bottone principale sta in fondo alla colonna dei comandi, non fisso. La divisione la fa `splitStage($app)` dopo ogni render: prende il primo figlio che corrisponde a `STAGE` (`.bcard, .qcard, .photo, .artstage`) e mette tutto quello che segue in `.sb` (tranne `.scores`). Sul telefono `.split`, `.sa` e `.sb` hanno `display:contents`, quindi non cambiano nulla. I blocchi senza divisione restano larghi al massimo 760 px, centrati. Hover solo con mouse (`hover:hover and pointer:fine`).
- Non chiamare `game` la classe del contenitore: esiste già `.game` (riquadro bianco). Si chiama `.split.duo`.
- Immagini nitide: su schermi ≥ 720 px `upgradeImgs` scarica in sottofondo la versione 960 px da `upload.wikimedia.org` (percorsi in `embData().hi`) e la sostituisce a quella incorporata (`HIC`); senza rete resta quella incorporata.

## Regole del progetto

- **Non inventare regole o meccaniche di gioco che l'utente non ha chiesto**: se una regola non è chiara, chiedere prima di implementarla.

- Niente `confirm()`/`alert()`: in alcuni visualizzatori non funzionano. Le conferme si fanno con `ask()` o con l'attributo `data-ask` sul bottone.
- `localStorage`, `sessionStorage` e `history` solo tramite `sget/sset/sdel/setUrl` (in alcuni visualizzatori sono bloccati). Gli errori del nostro codice compaiono in una barra rossa in pagina (`showErr`).

- Sempre sicuro su mobile: niente overflow orizzontale, bottoni grandi, `env(safe-area-inset-*)`.
- Ogni valore che arriva dagli altri giocatori (nomi, pid, testi) va passato da `esc()` prima di finire nell'HTML, anche negli attributi `data-*`.
- Testare ogni modifica con le simulazioni in `tests/` (serve un server locale: `python3 -m http.server 8765` dalla cartella del progetto; Playwright Python):
  - `test_coco.py`, `test_auction.py`: i due giochi originali.
  - `test_bots.py`: modalità prova con i bot in tutti e cinque i giochi e ruota dei giochi.
  - `test_tour.py`: torneo completo (punti per posizione, pareggi), spareggio con la bomba (parole rifiutate, timer, vite, vincitore), campione a squadre.
  - `test_dev.py`: password della modalità sviluppatore, avvio diretto di ogni gioco, scorrimento automatico verso ruote e bottone Avvia.
  - `test_layout.py`: telefono, iPad verticale, iPad orizzontale e PC: home, lobby e giochi in una o due colonne, niente overflow, bottone sotto la mappa visibile senza scorrere.
  - `test_net.py`: rete lenta: niente richieste esterne per caratteri e librerie, sito salvato e riaperto senza rete, avviso di versione diversa, Dove siamo? con le foto, server di appoggio.
  - `test_avatar.py`: personaggi: scelta in home e in lobby, bloccata in partita, valori non validi rifiutati.
  - `test_geo.py`: Dove siamo? con Street View finto: zone, punti, fortuna (bonus e malus), telefono e schermo largo, ritorno alle foto senza chiave.
  - `test_new.py`: ruota (tutti contro tutti e squadre), ruota dei giochi, Tabellone (turni, risposta nascosta ai giocatori, giudizio dell'host), Dove siamo?, Che anno è?, tenta la fortuna, overflow ed errori JS. Wikipedia, mappa e foto sono simulate con `tests/fixtures/`.

## Problemi aperti

- Dove siamo?: la chiave Google dell'utente è nel file (`GMAPS_KEY`) e Street View vero è stato provato dall'ambiente di sviluppo (Italia e mondo, malus compreso). La chiave è limitata al sito (`https://catypicci263-oss.github.io/*`) e a Maps JavaScript API: funziona solo dal sito pubblicato, non da `localhost` né dal file aperto da solo (lì si gioca con le foto). Provato dal sito il 21 dicembre: Street View in Italia e malus funzionano. `SV_COUNTRIES` è un elenco a memoria dei paesi coperti: se un paese non ha strade si riprova altrove. I test partono con `GMAPS_KEY=''` e usano un Google finto.
- Che anno è? ha solo 15 foto: aggiungerne (foto storiche libere con anno e luogo noti).

- Con i dati mobili (4G/5G) la connessione WebRTC diretta può fallire: ci sono i server di appoggio pubblici di PeerJS; per un server proprio (account Metered Open Relay, 20 GB/mese gratis) mettere le credenziali in `EXTRA_ICE`.
- Non incorporate (si cercano online): Asta "Autoritratto senza barba" e "La belle Romaine", 2 luoghi. Da verificare su una partita reale: luoghi di Dove siamo?, foto di Che anno è? (dall'ambiente di sviluppo Wikipedia non è raggiungibile, i test usano foto finte).
- Su iPhone, dentro il visualizzatore di file dell'app Claude, compare "Script error.": viene da uno script esterno o dal visualizzatore (non dà dettagli). Da verificare aprendo la pagina in Safari.
- Il Tabellone ha 36 categorie × 5 domande: le domande su rap e YouTube vanno ricontrollate dall'utente giocando.
