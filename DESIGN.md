# Il Torneo del Presidente: design

Stile scelto: **app party classica**, fatta bene. Asticella di cura: Gartic Phone (giocoso, colori vivi, bordi spessi), senza copiarne la grafica.

## Scena d'uso

Amici in salotto, la sera, ognuno col suo telefono in mano; uno fa da host. Gli schermi devono leggersi a colpo d'occhio, con bottoni grandi e stati chiarissimi (tocca a te / hai già risposto / aspetta).

## Colore

Strategia: **un colore pieno che domina** (viola `--bg #5b3fe4` con motivo di doodle bianchi all'11%), pannelli bianchi, e una palette di accenti con ruoli fissi.

| Ruolo | Token | Valore |
|---|---|---|
| Inchiostro (testo, contorni, ombre) | `--ink` | `#1f1846` |
| Azione principale | `--yellow` | `#ffc83a` |
| Azione host / secondaria | `--blue` | `#3e8bff` |
| Conferma, giusto | `--green` | `#2dcb7a` |
| Rischio, malus, tempo che scade | `--coral` | `#ff6a4d` |
| Superficie tenue nei pannelli | `--soft` | `#f2eeff` |
| Testo secondario su bianco | `--mut` | `#5f5689` |

- Colori dei giocatori: `PCOLORS` (pastello vivi, testo inchiostro). Squadre: Rossi `#ff6b6b`, Blu `#6aa6ff`, Gialli `#ffd04a`, Verdi `#4fd88f`.
- Ogni gioco ha un suo colore (`color` nel modulo): icona del gioco e accenti.
- Risposte del Tabellone: A corallo, B blu, C giallo (testo inchiostro), D verde, sempre con la lettera.

## Tipografia

- **Lilita One** per titoli, bottoni, numeri e punteggi (incorporato nel file).
- **Nunito** 700–900 per testi e interfaccia.
- Titoli sul fondo viola: bianchi con contorno e ombra inchiostro ("adesivo").

## Materiali e componenti

- Pannelli (`.card`): bianco, bordo 3px inchiostro, raggio 22px, ombra piena verso il basso `0 6px 0`.
- Bottoni (`.btn`): bordo 3px, ombra `0 5px 0`; premuti scendono di 4px (si "schiacciano"). Varianti: giallo (principale), `.alt` blu, `.ok` verde, `.danger` corallo, `.ghost` bianco.
- Controlli a segmenti (`.seg`) per le scelte brevi (modalità, numero di squadre); select nativi per le impostazioni.
- Avatar (`.av`): cerchio col colore scelto dal giocatore e il suo personaggio (20 disegni SVG: contorno inchiostro 2,5 su griglia 48, forme piene, pochi colori fissi per personaggio); le squadre restano con l'iniziale.
- Tenta la fortuna (`.luck`): riquadro tratteggiato con dado e interruttore; attivo diventa corallo pieno e il bottone di invio diventa corallo.
- Le eccezioni volute: la sala d'aste dell'Asta (cornice dorata, cartellino con serif) e la carta nera di Coco Rido restano oggetti "fisici" del loro gioco.

## Movimento

- Un solo momento forte: **la ruota** (3,4 s, decelerazione lunga, sincronizzata su tutti i telefoni) con il nome che "salta fuori" quando si ferma.
- Il resto è feedback breve: bottoni che si schiacciano, podio che cresce, bottone fisso che sale.
- Con `prefers-reduced-motion` tutto è fermo e la ruota mostra subito il risultato.

## Icone

Set SVG unico (`ICONS`, tratto 2,5, griglia 24, `currentColor`), chiamato con `I('nome')`. Niente emoji nell'interfaccia.

## Tema di Natale

Stesso stile "adesivo", altri colori: verde abete `#14603e` che domina (con alberi, pacchi, palline e bastoncini nel motivo), pannelli bianchi e grigio ghiaccio `#e9f3f5`, giallo per l'azione principale, rosso `#d02f39` per quella dell'host, inchiostro invariato. Neve e cappellini sono disegni con lo stesso contorno spesso degli avatar. Mentre si gioca la neve resta dietro alle schede.
