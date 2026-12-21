"""L'host vede cosa fanno i giocatori (richiesta dell'utente, 21 dicembre):
- Asta e Che anno è?: la risposta di ciascuno compare accanto al nome appena arriva;
- Dove siamo?: la risposta (paese/regione) accanto al nome, e toccando un nome l'host segue quel giocatore:
  la sua Street View (dove cammina e dove guarda) e il suo segnaposto, anche provvisorio.
Modalità prova con i bot, Google finto (tests/fixtures/gmaps-mock.js).
Serve un server locale: python3 -m http.server 8765 dalla cartella del progetto."""
import asyncio, json, os, sys
from playwright.async_api import async_playwright

HERE = os.path.dirname(__file__)
FIX = os.path.join(HERE, 'fixtures')
SHOTS = sys.argv[1] if len(sys.argv) > 1 else '.'
URL = 'http://localhost:8765/index.html'

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        fails = []
        def ok(cond, msg):
            print(('OK   ' if cond else 'FAIL ') + msg)
            if not cond: fails.append(msg)
        ctx = await b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
        async def route(r):
            u = r.request.url
            if 'localhost' in u: await r.continue_()
            elif 'maps.googleapis.com/maps/api/js' in u: await r.fulfill(path=os.path.join(FIX, 'gmaps-mock.js'), content_type='application/javascript')
            elif 'upload.wikimedia' in u: await r.fulfill(path=os.path.join(FIX, 'photo.jpg'), content_type='image/jpeg')
            else: await r.abort()
        await ctx.route('**/*', route)
        errs = []
        pg = await ctx.new_page()
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(URL)
        state = lambda js: pg.evaluate(js)
        shot = lambda n, full=False: pg.screenshot(path=os.path.join(SHOTS, n), full_page=full)
        async def tab(t): await pg.click(f'#tbar [data-tab={t}]'); await pg.wait_for_timeout(250)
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
        await pg.evaluate("GMAPS_KEY='TEST'")
        await tab('host')

        # ---------- Dove siamo? ----------
        await pg.evaluate("H.sel='geo'; commit()"); await pg.wait_for_timeout(150)
        await pg.select_option('[data-chg=geoZone]', 'italy'); await pg.select_option('[data-chg=geoRounds]', '3'); await pg.select_option('[data-chg=geoTimer]', '0')
        await pg.evaluate("window.botMove = () => null")   # i bot stanno fermi: rispondono quando lo dice il test
        await pg.click('[data-act=start]')
        ok(await until("H.S.game && H.S.game.phase === 'guess'"), 'Dove siamo?: round pronti')
        it = await state("H.S.game.items[0]")
        me = await state("P.pid")
        await pg.wait_for_timeout(200)
        t = await pg.inner_text('#app')
        ok('Tocca un nome' in t and await pg.locator('.card.watch').count() == 0, 'host: si sceglie chi guardare, all\'inizio nessuno')
        ok(await pg.locator('li.watchable').count() == 4, 'host: i 4 nomi si possono toccare')

        # il giocatore cammina, si gira e mette un segnaposto provvisorio
        await tab('me'); await pg.wait_for_timeout(300)
        await pg.evaluate("SV.pano.setPano('P45.4642_9.1900'); SV.pano.setPov({heading: 123, pitch: -7}); SV.pano.setZoom(1.5)")
        await pg.click('[data-act=mapopen]'); await pg.wait_for_timeout(400)
        box = await pg.locator('.mapsheet .mapslot').bounding_box()
        await pg.mouse.click(box['x'] + box['width'] * 0.5, box['y'] + box['height'] * 0.45); await pg.wait_for_timeout(700)
        pin = await state("P.pin")
        L = await state("H.live && H.live[P.pid]")
        ok(bool(L) and L.get('pano') == 'P45.4642_9.1900' and L.get('h') == 123 and L.get('p') == -7 and L.get('z') == 1.5, 'il telefono manda all\'host panorama, direzione e zoom')
        ok(bool(L) and L.get('pos') and abs(L['pos']['lat'] - 45.4642) < 1e-6, 'e dove si trova')
        ok(bool(L) and L.get('pin') and abs(L['pin']['lat'] - pin['lat']) < 1e-9, 'e il segnaposto provvisorio')
        ok(not await state("Object.values(H.S.game.guesses).length"), 'il segnaposto provvisorio non è una risposta')
        views = await state("JSON.stringify(H.S.order.map(id => viewFor(id)))")
        ok('P45.4642_9.1900' not in views, 'nessun giocatore riceve dove sono gli altri')
        await pg.click('[data-act=mapclose]')

        # l'host tocca il nome e segue il giocatore
        await tab('host')
        await pg.click(f'li.watchable[data-pid="{me}"]'); await pg.wait_for_timeout(500)
        ok(await pg.locator('.card.watch').count() == 1 and 'Stai guardando Anna' in await pg.inner_text('.card.watch'), 'host: tocco il nome e vedo il suo schermo')
        ok(await pg.locator(f'li.watchable.on[data-pid="{me}"]').count() == 1, 'host: il nome scelto è evidenziato')
        ok(await state("WV.pano && WV.pano.getPano()") == 'P45.4642_9.1900', 'host: stessa Street View del giocatore')
        ok(await state("WV.pano.getPov().heading") == 123 and await state("WV.pano.getPov().pitch") == -7, 'host: guarda nella stessa direzione')
        ok(await state("WV.pano.opts.linksControl === false && WV.pano.opts.clickToGo === false"), 'host: guarda e basta, non cammina al posto suo')
        ok(await state("SV.pano.getPano()") == 'P45.4642_9.1900', 'il panorama del giocatore non cambia')
        ws = await pg.inner_text('#wstat')
        ok('Segnaposto provvisorio' in ws and 'Italia' in ws, 'host: vede il segnaposto provvisorio e dove l\'ha messo: ' + ws.replace('\n', ' | '))
        ok('Lombardia' in ws, 'host: vede dove si trova in Street View (Milano → Lombardia)')
        ok(await pg.locator('.watchmap .wm-pin').count() == 3, 'host: mappa con punto giusto, pallino di dove cammina e segnaposto')
        await shot('watch_host.png')
        await shot('watch_host_full.png', True)

        # aggiornamenti in diretta senza ridisegnare la pagina
        await pg.evaluate("document.querySelector('.card.watch').dataset.mark = '1'")
        await pg.evaluate(f"hostOnMsg({{pid: '{me}'}}, {{t: 'live', n: 1, pano: 'P41.9028_12.4964', h: 200, p: 5, z: 0, lat: 41.9028, lng: 12.4964, pin: {{lat: 41.9, lng: 12.5}}}})")
        await pg.wait_for_timeout(200)
        ok(await state("WV.pano.getPano()") == 'P41.9028_12.4964' and await state("WV.pano.getPov().heading") == 200, 'host: segue i passi in diretta')
        ok(await state("document.querySelector('.card.watch').dataset.mark") == '1', 'host: la pagina non si ridisegna a ogni passo')
        ws = await pg.inner_text('#wstat')
        ok('Lazio' in ws, 'host: posto aggiornato (Roma → Lazio)')
        # messaggi non validi o vecchi: ignorati
        await pg.evaluate(f"hostOnMsg({{pid: '{me}'}}, {{t: 'live', n: 1, pano: '<img src=x onerror=alert(1)>', h: 1}})")
        ok(await state("H.live[P.pid].pano") == 'P41.9028_12.4964', 'panorama non valido rifiutato (resta l\'ultimo buono)')
        await pg.evaluate(f"hostOnMsg({{pid: '{me}'}}, {{t: 'live', n: 2, pano: 'VECCHIO', h: 1}})")
        ok(await state("H.live[P.pid].pano") == 'P41.9028_12.4964', 'messaggio di un altro round ignorato')
        await pg.evaluate("hostOnMsg({pid: 'nessuno'}, {t: 'live', n: 1, pano: 'X', h: 1})")
        ok(not await state("H.live.nessuno"), 'messaggio di chi non è in stanza ignorato')

        # un bot non manda niente: l'host lo vede scritto
        bot = await state("H.S.order.find(id => H.S.players[id].bot)")
        await pg.click(f'li.watchable[data-pid="{bot}"]'); await pg.wait_for_timeout(300)
        ws = await pg.inner_text('#wstat')
        ok('Non ha ancora messo il segnaposto' in ws and 'Aspetto' in ws, 'host: chi non ha ancora mandato niente')
        # risposte confermate: accanto al nome compare il posto
        await pg.evaluate(f"GAMES.geo.onAction(H.S, '{bot}', {{type: 'guess', v: {{lat: 48.8566, lng: 2.3522}}}}); commit()"); await pg.wait_for_timeout(300)
        row = await pg.inner_text(f'li.watchable[data-pid="{bot}"]')
        ok('Francia' in row, 'host: la risposta del bot compare subito accanto al nome: ' + row.replace('\n', ' '))
        ws = await pg.inner_text('#wstat')
        ok('Segnaposto confermato' in ws and 'Francia' in ws, 'host: segnaposto confermato nel riquadro')
        # chiudi
        await pg.click('.card.watch [data-act=hwatch]'); await pg.wait_for_timeout(200)
        ok(await pg.locator('.card.watch').count() == 0, 'host: Chiudi toglie il riquadro')
        # rivelazione e round dopo: si ricomincia pulito
        await pg.click('[data-act=hg][data-a=reveal]'); await pg.wait_for_timeout(300)
        await pg.click('[data-act=hg][data-a=next]'); await pg.wait_for_timeout(300)
        await pg.click(f'li.watchable[data-pid="{me}"]'); await pg.wait_for_timeout(300)
        ws = await pg.inner_text('#wstat')
        ok('Non ha ancora messo il segnaposto' in ws, 'round 2: niente del round prima')
        await tolobby()

        # ---------- Asta ----------
        await pg.evaluate("H.sel='auction'; commit()"); await pg.wait_for_timeout(150)
        await pg.click('[data-act=start]'); await until("H.S.game && H.S.game.phase === 'guess'")
        await pg.evaluate(f"GAMES.auction.onAction(H.S, '{bot}', {{type: 'guess', v: 1250000}}); commit()"); await pg.wait_for_timeout(200)
        row = await pg.inner_text('.plist li:has(.state.done)')
        ok('1.250.000 €' in row, 'Asta: l\'host vede l\'offerta appena arriva: ' + row.replace('\n', ' '))
        ok(await pg.locator('li.watchable').count() == 0, 'Asta: niente "guarda" (solo in Dove siamo?)')
        await shot('watch_auction.png')
        await tolobby()

        # ---------- Che anno è? ----------
        await pg.evaluate("H.sel='time'; commit()"); await pg.wait_for_timeout(150)
        await pg.click('[data-act=start]'); await until("H.S.game && H.S.game.phase === 'guess'")
        await pg.evaluate(f"GAMES.time.onAction(H.S, '{bot}', {{type: 'guess', v: {{y: 1969, lat: 40.85, lng: 14.27}}}}); commit()"); await pg.wait_for_timeout(200)
        row = await pg.inner_text('.plist li:has(.state.done)')
        ok('1969' in row and 'Campania' in row, 'Che anno è?: l\'host vede anno e luogo appena arrivano: ' + row.replace('\n', ' '))
        await shot('watch_time.png')

        ok(not errs, 'nessun errore JS: ' + '; '.join(errs))
        print('FALLITI:', fails or 'nessuno')
        await b.close()
        if fails: sys.exit(1)

asyncio.run(main())
