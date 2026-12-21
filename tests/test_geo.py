"""Dove siamo? con Street View, in modalità prova contro i bot. Google è finto (tests/fixtures/gmaps-mock.js).
Serve un server locale: python3 -m http.server 8765 dalla cartella del progetto."""
import asyncio, json, os, sys, math
from urllib.parse import urlparse, parse_qs
from playwright.async_api import async_playwright

HERE = os.path.dirname(__file__)
FIX = os.path.join(HERE, 'fixtures')
SHOTS = sys.argv[1] if len(sys.argv) > 1 else '.'
URL = 'http://localhost:8765/index.html'

def wiki_answer(url):
    titles = parse_qs(urlparse(url).query).get('titles', [''])[0].split('|')
    pages = {str(-i - 1): {'title': t, 'thumbnail': {'source': 'https://upload.wikimedia.org/fake/%d.jpg' % i}} for i, t in enumerate(titles)}
    return json.dumps({'query': {'pages': pages}})

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        fails = []
        def ok(cond, msg):
            print(('OK   ' if cond else 'FAIL ') + msg)
            if not cond: fails.append(msg)
        for vw, vh, wide in [(390, 844, False), (1280, 860, True)]:
            print('== schermo', vw, 'x', vh)
            ctx = await b.new_context(viewport={'width': vw, 'height': vh}, is_mobile=not wide, has_touch=not wide)
            async def route(r):
                u = r.request.url
                if 'localhost' in u or 'fonts.g' in u: await r.continue_()
                elif 'maps.googleapis.com/maps/api/js' in u: await r.fulfill(path=os.path.join(FIX, 'gmaps-mock.js'), content_type='application/javascript')
                elif 'wikipedia.org/w/api.php' in u: await r.fulfill(body=wiki_answer(u), content_type='application/json')
                elif 'upload.wikimedia' in u: await r.fulfill(path=os.path.join(FIX, 'photo.jpg'), content_type='image/jpeg')
                else: await r.abort()
            await ctx.route('**/*', route)
            errs = []
            pg = await ctx.new_page()
            pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.goto(URL)
            shot = lambda n, full=False: pg.screenshot(path=os.path.join(SHOTS, ('w_' if wide else '') + n), full_page=full)
            state = lambda js: pg.evaluate(js)
            async def tab(t): await pg.click(f'#tbar [data-tab={t}]'); await pg.wait_for_timeout(200)
            async def until(js, ms=20000):
                for _ in range(ms // 200):
                    if await state(js): return True
                    await pg.wait_for_timeout(200)
                return False
            async def tolobby():
                await pg.click('[data-act=tolobby]')
                if await pg.locator('.modal').count(): await pg.click('.modal [data-m=y]')
                await pg.wait_for_timeout(150)
            await pg.fill('#iname', 'Anna'); await pg.click('[data-act=prova]'); await pg.wait_for_timeout(300)
            await pg.evaluate("GMAPS_KEY=''")   # nel file c'è la chiave vera: i test partono senza
            await tab('host')

            if not wide:
                # --- senza chiave: si gioca con le foto ---
                await pg.evaluate("H.sel='geo'; commit()"); await pg.wait_for_timeout(150)
                ok('Manca la chiave Google' in await pg.inner_text('#app'), 'senza chiave: le impostazioni lo dicono')
                ok(await pg.locator('[data-chg=geoZone]').count() == 0 and await pg.locator('[data-chg=geoMode]').count() == 0, 'senza chiave: niente scelta di zona e modo (si gioca con le foto)')
                ok(await pg.locator('[data-chg=geoTimer] option[value="300"]').count() == 1, 'tempi lunghi per camminare (fino a 5 minuti)')
                await pg.select_option('[data-chg=geoTimer]', '0')
                await pg.click('[data-act=start]'); await until("H.S.game && H.S.game.phase === 'guess'")
                ok(await state("H.S.game.items.every(i => i.fb && !i.sv)"), 'senza chiave: round con le foto')
                await tab('me')
                ok('Street View non è disponibile' in await pg.inner_text('#app'), 'senza chiave: avviso al giocatore')
                ok(await pg.locator('.photo').count() == 1 and await pg.locator('[data-act=geoluck]').count() == 0, 'senza chiave: foto e niente fortuna (il malus non si può applicare)')
                await tab('host'); await tolobby()

            # --- con la chiave, zona Italia ---
            await pg.evaluate("GMAPS_KEY='TEST'; H.sel='geo'; commit()"); await pg.wait_for_timeout(150)
            ok('Manca la chiave' not in await pg.inner_text('#app'), 'con la chiave niente avviso')
            ok(await pg.locator('[data-chg=geoZone] option').count() == 3, 'tre zone: mondo, Europa, Italia')
            await pg.select_option('[data-chg=geoZone]', 'italy'); await pg.select_option('[data-chg=geoRounds]', '3'); await pg.select_option('[data-chg=geoTimer]', '0')
            ok(await state("H.S.settings.geoZone") == 'italy' and await state("H.S.settings.geoRounds") == 3, 'impostazioni salvate (zona come testo, round come numero)')
            await pg.click('[data-act=start]')
            ok(await until("H.S.game && H.S.game.phase === 'guess'"), 'Italia: round pronti')
            items = await state("H.S.game.items")
            ok(len(items) == 3 and all(i.get('sv') for i in items), 'Italia: 3 round con Street View')
            ok(all(i['country'] == 'Italia' and i['region'] for i in items), 'Italia: tutti in Italia, con la regione: ' + ', '.join(i['region'] or '?' for i in items))
            ok(all(5 < i['lat'] < 48 and 6 < i['lng'] < 19 for i in items), 'Italia: coordinate dentro l\'Italia')
            await tab('me'); await pg.wait_for_timeout(400)
            iv = await state("P.view.item")
            ok(set(iv.keys()) <= {'sv', 'pano', 'heading', 'zone'}, 'il giocatore non riceve coordinate, paese o regione: ' + ','.join(iv.keys()))
            ok(await pg.locator('.svslot.ready #svbox .fakesv').count() == 1, 'Street View caricato nel riquadro')
            ok(await state("SV.pano.getPano()") == items[0]['pano'], 'si parte dal panorama del round')
            ok(await state("SV.pano.opts.linksControl === true && SV.pano.opts.clickToGo === true"), 'si può camminare')
            ok(await state("SV.pano.opts.addressControl === false && SV.pano.opts.showRoadLabels === false"), 'niente indirizzo né nomi delle strade')
            vis = await pg.evaluate("(() => { const r = document.querySelector('.svslot').getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight + 2 && r.height > 280; })()")
            ok(vis, 'Street View tutto visibile senza scorrere')
            if not wide:
                ok(await pg.evaluate("document.querySelector('.mapsheet').getBoundingClientRect().top >= innerHeight - 2"), 'telefono: la mappa è chiusa sotto lo schermo')
                ok(await pg.is_visible('[data-act=mapopen]'), 'telefono: bottone Apri la mappa')
            else:
                ok(not await pg.is_visible('[data-act=mapopen]'), 'schermo largo: niente bottone, mappa già a destra')
                sv = await pg.locator('.svslot').bounding_box(); ms = await pg.locator('.mapsheet .mapslot').bounding_box()
                ok(ms['x'] > sv['x'] + sv['width'] - 5, 'schermo largo: Street View a sinistra, mappa a destra')
                ok(await pg.evaluate("(() => { const b = document.querySelector('[data-act=rgsend]').getBoundingClientRect(), s = document.querySelector('.scores'); return b.bottom <= (s ? s.getBoundingClientRect().top : innerHeight) + 1; })()"), 'schermo largo: bottone Conferma visibile, sopra la barra dei punti')
            await shot('g_sv_start.png')
            # round 1: chi cammina non può più tentare la fortuna
            ok(await pg.is_visible('[data-act=geoluck]'), 'round 1: bottone Tenta la fortuna')
            ok(await pg.evaluate("(() => { const b = document.querySelector('.hint.svluck').getBoundingClientRect(), s = document.querySelector('.sticky:not(.mapsheet *)') || document.querySelector('.scores'); return b.bottom <= (s && getComputedStyle(s).position === 'fixed' ? s.getBoundingClientRect().top : innerHeight) + 1; })()"), 'Tenta la fortuna e spiegazione visibili senza scorrere')
            await pg.evaluate("SV.pano.setPano('PASSO1')"); await pg.wait_for_timeout(100)
            ok(await pg.locator('[data-act=geoluck]').count() == 0, 'dopo aver camminato la fortuna sparisce (solo a inizio round)')
            await pg.click('.svhome'); await pg.wait_for_timeout(100)
            ok(await state("SV.pano.getPano()") == items[0]['pano'], 'Al punto di partenza riporta all\'inizio')
            # segnaposto e conferma
            if not wide:
                await pg.click('[data-act=mapopen]'); await pg.wait_for_timeout(400)
                ok(await pg.evaluate("document.querySelector('.mapsheet').getBoundingClientRect().top < innerHeight / 2"), 'telefono: la mappa si apre dal basso')
                await shot('g_sheet.png')
            ok(await pg.locator('[data-act=rgsend]').is_disabled(), 'senza segnaposto non si conferma')
            box = await pg.locator('.mapsheet .mapslot').bounding_box()
            await pg.mouse.click(box['x'] + box['width'] * 0.5, box['y'] + box['height'] * 0.45); await pg.wait_for_timeout(200)
            ok(await state("!!P.pin") and 40 < await state("P.pin.lat") < 47, 'segnaposto messo (la mappa parte sull\'Italia)')
            await pg.click('[data-act=rgsend]'); await pg.wait_for_timeout(300)
            ok(await state("!!H.S.game.guesses[P.pid]"), 'risposta mandata')
            ok(await until("H.S.game.phase === 'reveal'", 30000), 'i bot rispondono, si arriva alla rivelazione')
            await pg.wait_for_timeout(300)
            txt = await pg.inner_text('#app')
            ok('Eravamo in' in txt and items[0]['region'] in txt, 'rivelazione con la regione')
            if not wide: ok(await pg.evaluate("document.querySelector('.reveal').getBoundingClientRect().top < innerHeight * 0.75"), 'telefono: alla rivelazione Street View si rimpicciolisce e il risultato si vede subito')
            ok(await pg.locator('a[href*="map_action=pano"]').count() == 1, 'link al punto su Google Maps')
            res = await state("H.S.game.results")
            ok(all(0 <= r['pts'] <= 5000 for r in res), 'punti tra 0 e 5000: ' + ', '.join(str(r['pts']) for r in res))
            mine = [r for r in res if r['pid'] == await state('P.pid')][0]
            exp = await state("geoPts(kmBetween(H.S.game.items[0], H.S.game.results.find(r => r.pid === P.pid).guess), 1600)")
            ok(mine['pts'] == exp, 'i miei punti seguono la scala della zona Italia')
            await shot('g_reveal.png', True)
            await tab('host'); await pg.click('[data-act=hg][data-a=next]'); await tab('me'); await pg.wait_for_timeout(400)
            # round 2: tenta la fortuna
            ok(await state("SV.pano.getPano()") == items[1]['pano'], 'round 2: nuovo panorama')
            ok(await pg.is_visible('[data-act=geoluck]'), 'round 2: la fortuna torna (non avevo ancora tentato)')
            await pg.click('[data-act=geoluck]'); await pg.wait_for_timeout(400)
            kind = await state("P.view.lucky")
            ok(kind in ('bonus', 'malus'), 'fortuna tentata: ' + str(kind))
            ok(await pg.locator('[data-act=geoluck]').count() == 0, 'la fortuna non si può ritentare')
            ok(await state("H.S.game.luckUsed[P.pid]") == 1, 'una volta a partita')
            async def check(kind, it):
                t = await pg.inner_text('#app')
                if kind == 'bonus':
                    ok('La regione è: ' + it['region'] in t, 'bonus: dice la regione giusta')
                    ok(await state("SV.pano.opts.linksControl === true"), 'bonus: si può camminare')
                else:
                    ok('puoi solo girarti' in t, 'malus: avviso')
                    ok(await state("SV.pano.opts.linksControl === false && SV.pano.opts.clickToGo === false && SV.pano.opts.keyboardShortcuts === false"), 'malus: niente frecce né clic per camminare')
                    await pg.evaluate("SV.pano.setPano('SCAPPO')"); await pg.wait_for_timeout(100)
                    ok(await state("SV.pano.getPano()") == it['pano'], 'malus: se si sposta torna al punto di partenza')
                    ok(await pg.locator('.svhome').count() == 0, 'malus: niente bottone per tornare (non serve)')
            await check(kind, items[1]); await shot('g_luck_' + kind + '.png')
            if not wide: await pg.click('[data-act=mapopen]'); await pg.wait_for_timeout(400)
            box = await pg.locator('.mapsheet .mapslot').bounding_box()
            await pg.mouse.click(box['x'] + box['width'] * 0.4, box['y'] + box['height'] * 0.5); await pg.wait_for_timeout(200)
            await pg.click('[data-act=rgsend]'); await pg.wait_for_timeout(300)
            await tab('host'); await pg.click('[data-act=hg][data-a=reveal]'); await pg.wait_for_timeout(300)
            res = await state("H.S.game.results")
            ok(any(kind in (r.get('note') or '') for r in res), 'la rivelazione dice chi aveva ' + kind)
            await pg.click('[data-act=hg][data-a=next]'); await tab('me'); await pg.wait_for_timeout(400)
            # round 3: l'altro esito (forzato per provarlo) e il malus finisce col round
            ok(await state("SV.pano.opts.linksControl === true"), 'round 3: si cammina di nuovo')
            ok(await pg.locator('[data-act=geoluck]').count() == 0, 'round 3: fortuna già usata')
            other = 'malus' if kind == 'bonus' else 'bonus'
            await pg.evaluate("H.S.game.lucky[P.pid] = { idx: H.S.game.idx, kind: '%s' }; commit()" % other); await pg.wait_for_timeout(400)
            await check(other, items[2]); await shot('g_luck_' + other + '.png')
            ok(await pg.locator('.svslot.ready #svbox').count() == 1 and await state("__gmCalls.panos") == 1, 'il panorama non viene ricreato a ogni aggiornamento')
            await tab('host'); await pg.click('[data-act=hg][data-a=reveal]'); await pg.click('[data-act=hg][data-a=next]'); await pg.wait_for_timeout(300)
            ok(await state("H.S.game.phase") == 'over', 'fine partita')
            await tolobby()

            if not wide:
                # --- zone Europa e mondo ---
                for zone in ['europe', 'world']:
                    await pg.evaluate("H.sel='geo'; commit()"); await pg.wait_for_timeout(100)
                    await pg.select_option('[data-chg=geoZone]', zone); await pg.select_option('[data-chg=geoRounds]', '10')
                    await pg.click('[data-act=start]')
                    ok(await until("H.S.game && H.S.game.phase === 'guess'"), zone + ': round pronti')
                    its = await state("H.S.game.items")
                    ok(len(its) == 10 and all(i.get('sv') for i in its), zone + ': 10 round con Street View')
                    if zone == 'europe': ok(all(i['cont'] == 'Europa' for i in its), 'Europa: tutti in Europa: ' + ', '.join(sorted(set(i['country'] for i in its))))
                    else: ok(all(i['cont'] for i in its) and len(set(i['cont'] for i in its)) >= 2, 'mondo: continenti diversi: ' + ', '.join(sorted(set(i['cont'] for i in its))))
                    d = await state("Math.min(...H.S.game.items.flatMap((a, i) => H.S.game.items.slice(i + 1).map(b => kmBetween(a, b))))")
                    ok(d > 30, zone + ': luoghi lontani tra loro (minimo %d km)' % d)
                    await tolobby()
                # punti
                ok(await state("geoPts(0, 14917)") == 5000 and await state("geoPts(0.02, 1600)") == 5000, 'punti: 5000 sul punto')
                ok(await state("geoPts(1000, 14917)") == round(5000 * math.exp(-10 * 1000 / 14917)), 'punti mondo a 1000 km')
                ok(await state("geoPts(100, 1600) < geoPts(100, 5600) && geoPts(100, 5600) < geoPts(100, 14917)"), 'più la zona è piccola, più serve precisione')
                # Google non risponde: foto
                await pg.evaluate("GMAPS_KEY='TEST'; GM=null; GM_BAD=true; H.sel='geo'; commit()")
                await pg.click('[data-act=start]'); await until("H.S.game && H.S.game.phase === 'guess'")
                ok(await state("H.S.game.items.every(i => i.fb)"), 'chiave rifiutata da Google: si gioca con le foto')
                await tolobby()
            ok(not errs, 'nessun errore JS ' + str(errs))
            await ctx.close()
        await b.close()
        print('FALLITI:', fails if fails else 'nessuno')
        if not fails: print('TUTTO OK')
asyncio.run(main())
