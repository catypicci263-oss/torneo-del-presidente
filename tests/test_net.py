"""Rete lenta: niente richieste esterne per caratteri e librerie, sito salvato sul telefono (service worker),
avviso di versione diversa, Dove siamo? con le foto, server di appoggio.
Serve un server locale: python3 -m http.server 8765 dalla cartella del progetto."""
import asyncio, os, sys
from playwright.async_api import async_playwright
HERE = os.path.dirname(__file__)
MOCK = open(os.path.join(HERE, 'mockpeer.js')).read()
URL = 'http://localhost:8765/index.html'
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        fails = []; errs = []
        def ok(c, m):
            print(('OK   ' if c else 'FAIL ') + m)
            if not c: fails.append(m)
        # --- 1. stanza vera simulata: nessuna richiesta fuori dal sito ---
        ctx = await b.new_context(viewport={'width': 390, 'height': 844})
        ext = []
        async def route(r):
            u = r.request.url
            if 'localhost' in u: await r.continue_()
            else: ext.append(u); await r.abort()
        await ctx.route('**/*', route)
        await ctx.route('**/vendor/peerjs.min.js', lambda r: r.fulfill(body=MOCK, content_type='application/javascript'))
        host = await ctx.new_page(); host.on('pageerror', lambda e: errs.append(str(e)))
        await host.goto(URL); await host.wait_for_timeout(300)
        ok(await host.evaluate("document.fonts.check('800 16px Nunito')"), 'carattere Nunito disponibile senza Google Fonts')
        ok('Nunito' in (await host.evaluate("getComputedStyle(document.querySelector('.lede') || document.body).fontFamily")), 'il testo usa Nunito')
        await host.click('[data-act=host]'); await host.wait_for_timeout(600)
        ok(await host.locator('.qr svg').count() == 1, 'QR della stanza disegnato con la libreria locale')
        code = (await host.inner_text('.code')).strip()
        pl = await ctx.new_page(); pl.on('pageerror', lambda e: errs.append(str(e)))
        await pl.goto(URL + '?r=' + code); await pl.fill('#iname', 'Anna'); await pl.click('[data-act=join]'); await host.wait_for_timeout(600)
        ok('sei dentro' in await pl.inner_text('#app'), 'il giocatore entra')
        ok(not ext, 'nessuna richiesta fuori dal sito: ' + ', '.join(sorted(set(u.split('/')[2] for u in ext))))
        ok(await pl.locator('[data-act=reloadnew]').count() == 0, 'stessa versione: nessun avviso')
        await host.evaluate("const o = viewFor; viewFor = pid => Object.assign(o(pid), { ver: 'vecchia' }); commit()"); await pl.wait_for_timeout(400)
        ok(await pl.locator('[data-act=reloadnew]').count() == 1 and 'stessa versione' in await pl.inner_text('#app'), 'versione diversa dall\'host: avviso con Aggiorna')
        # server di appoggio
        ok(await host.evaluate("JSON.stringify(peerOpts())") == '{"debug":0}', 'senza server proprio: impostazioni di PeerJS (con i suoi server pubblici)')
        cfg = await host.evaluate("EXTRA_ICE.push({ urls: 'turn:esempio:3478', username: 'u', credential: 'c' }); const o = peerOpts(); EXTRA_ICE.pop(); o")
        urls = [s['urls'] for s in cfg['config']['iceServers']]
        ok(len(urls) == 3 and 'turn:esempio:3478' in urls and any('peerjs.com' in str(x) for x in urls), 'con un server proprio si aggiunge a quelli di PeerJS')
        await ctx.close()
        # --- 2. Dove siamo? con le foto (rete lenta): Google non viene chiamato ---
        ctx = await b.new_context(viewport={'width': 390, 'height': 844})
        goog = []
        async def route2(r):
            u = r.request.url
            if 'localhost' in u: await r.continue_()
            else:
                if 'google' in u: goog.append(u)
                await r.abort()
        await ctx.route('**/*', route2)
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(URL); await pg.fill('#iname', 'Anna'); await pg.click('[data-act=prova]'); await pg.wait_for_timeout(300)
        await pg.click('#tbar [data-tab=host]')
        await pg.evaluate("GMAPS_KEY='TEST'; H.sel='geo'; commit()"); await pg.wait_for_timeout(150)
        ok(await pg.locator('[data-chg=geoMode]').count() == 1, 'Dove siamo?: l\'host sceglie Street View o foto')
        await pg.select_option('[data-chg=geoMode]', 'photo'); await pg.wait_for_timeout(150)
        ok(await pg.locator('[data-chg=geoZone]').count() == 0, 'con le foto non si sceglie la zona (sono luoghi di tutto il mondo)')
        await pg.select_option('[data-chg=geoTimer]', '0'); await pg.click('[data-act=start]')
        for _ in range(50):
            if await pg.evaluate("H.S.game && H.S.game.phase === 'guess'"): break
            await pg.wait_for_timeout(200)
        ok(await pg.evaluate("H.S.game.items.every(i => i.ph && !i.sv && !i.fb)"), 'round con le foto, senza avviso di errore')
        await pg.click('#tbar [data-tab=me]'); await pg.wait_for_timeout(300)
        ok('Street View non è disponibile' not in await pg.inner_text('#app') and await pg.locator('.photo').count() == 1, 'il giocatore vede la foto e nessun avviso')
        ok(not goog, 'Google non viene chiamato: ' + str(goog[:2]))
        await ctx.close()
        # --- 3. sito salvato sul telefono: si riapre senza rete ---
        ctx = await b.new_context(viewport={'width': 390, 'height': 844}, service_workers='allow')
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto('http://localhost:8765/')
        ok(await pg.evaluate("!!navigator.webdriver"), '(nei test il service worker non parte da solo: lo registro a mano)')
        await pg.evaluate("navigator.serviceWorker.register('sw.js').then(() => navigator.serviceWorker.ready)")
        await pg.wait_for_timeout(800)
        cached = await pg.evaluate("caches.open('torneo-v1').then(c => c.keys()).then(k => k.map(r => new URL(r.url).pathname))")
        ok('/' in cached and '/vendor/peerjs.min.js' in cached and '/vendor/qrcode.js' in cached, 'pagina e librerie salvate: ' + ', '.join(cached))
        await pg.reload(); await pg.wait_for_timeout(300)
        ok(await pg.evaluate("!!navigator.serviceWorker.controller"), 'la pagina passa dal service worker')
        await ctx.set_offline(True)
        await pg.reload(); await pg.wait_for_timeout(500)
        ok('il torneo' in (await pg.inner_text('#app')).lower(), 'senza rete la pagina si apre lo stesso')
        r = await pg.evaluate("fetch('vendor/peerjs.min.js').then(r => r.ok).catch(() => false)")
        ok(r, 'senza rete la libreria di collegamento è disponibile')
        await ctx.set_offline(False)
        # pagina nuova sul server: alla riapertura arriva quella nuova
        await pg.reload(); await pg.wait_for_timeout(500)
        ok(await pg.evaluate("typeof VERSION") == 'string', 'con la rete la pagina si aggiorna dal sito')
        await ctx.close()
        ok(not errs, 'nessun errore JS ' + str(errs))
        await b.close()
        print('FALLITI:', fails if fails else 'nessuno')
        if not fails: print('TUTTO OK')
asyncio.run(main())
