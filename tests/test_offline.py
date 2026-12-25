"""Senza internet: stanza col QR, tutto con la rete staccata e il sito aperto dalla copia salvata.
La fotocamera è finta: ogni telefono "inquadra" il QR disegnato sullo schermo dell'altro (window.__see).
Il test accende da solo un server (porta 8766), apre il sito su tre "telefoni" e poi lo SPEGNE: da lì in poi niente rete.
(set_offline di Playwright non va bene: blocca anche il collegamento diretto tra i telefoni.)"""
import asyncio, os, subprocess, sys, time
from playwright.async_api import async_playwright
SHOTS = os.environ.get('SHOTS')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = 'http://localhost:8766/'
CAM = """
(() => { const c = document.createElement('canvas'); c.width = 1280; c.height = 720; const x = c.getContext('2d');
  window.__see = null; let svg = null, im = null;
  setInterval(() => { x.fillStyle = '#777'; x.fillRect(0, 0, 1280, 720);
    if (window.__see !== svg) { svg = window.__see; im = null; if (svg) { const i = new Image(); i.onload = () => { im = i; }; i.src = 'data:image/svg+xml;utf8,' + encodeURIComponent(svg); } }
    if (im) { x.save(); x.translate(640, 360); x.rotate(.12); x.drawImage(im, -230, -230, 460, 460); x.restore(); } }, 60);
  const real = navigator.mediaDevices && navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
  if (real) navigator.mediaDevices.getUserMedia = async o => { if (window.__nocam) throw new DOMException('no', 'NotAllowedError'); window.__cams = (window.__cams || 0) + 1; await real({ video: true }); return c.captureStream(15); };
})();"""
QR = "(() => { const s = document.querySelector('.pairov .pqr svg'); if (!s) return null; const k = s.cloneNode(true); k.setAttribute('width', 460); k.setAttribute('height', 460); return new XMLSerializer().serializeToString(k); })()"
async def main():
    srv = subprocess.Popen([sys.executable, '-m', 'http.server', '8766', '-d', ROOT], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try: await asyncio.sleep(1); await run(srv)
    finally: srv.kill()
async def run(srv):
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream'])
        fails = []; errs = []; ext = []
        def ok(c, m):
            print(('OK   ' if c else 'FAIL ') + m, flush=True)
            if not c: fails.append(m)
        async def phone():
            ctx = await b.new_context(viewport={'width': 360, 'height': 640}, service_workers='allow', permissions=['camera'], has_touch=True, is_mobile=True, device_scale_factor=2)
            await ctx.add_init_script(CAM)
            pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.on('request', lambda r: ext.append(r.url) if r.url.startswith('http') and 'localhost' not in r.url else None)
            await pg.goto(SITE)
            await pg.evaluate("navigator.serviceWorker.register('sw.js').then(() => navigator.serviceWorker.ready)")
            for _ in range(40):
                if await pg.evaluate("offlineReady()"): break
                await pg.wait_for_timeout(100)
            return pg
        async def until(pg, js, t=15):
            end = time.time() + t
            while time.time() < end:
                if await pg.evaluate(js): return True
                await pg.wait_for_timeout(100)
            return False
        async def shot(pg, n):
            if SHOTS: await pg.screenshot(path=os.path.join(SHOTS, n + '.png'))
        async def pair(host, pl, wait=0):
            """il giocatore inquadra l'host, poi l'host inquadra il giocatore"""
            await until(host, "!!document.querySelector('.pairov .pqr svg')")
            await pl.evaluate("s => { window.__see = s; }", await host.evaluate(QR))
            r = await until(pl, "!!document.querySelector('.pairov .pqr svg')")
            if not r: return False
            if wait: await pl.wait_for_timeout(wait * 1000)
            await host.evaluate("s => { window.__see = s; }", await pl.evaluate(QR))
            r = await until(pl, "!!(P && P.connected && P.view)")
            await host.evaluate("window.__see = null"); await pl.evaluate("window.__see = null")
            return r
        host, anna, ugo = await asyncio.gather(phone(), phone(), phone())
        srv.kill(); srv.wait()
        for pg in (host, anna, ugo): await pg.reload(); await pg.wait_for_timeout(200)
        ok(await host.evaluate("!!document.querySelector('.brand')") and not await host.evaluate("fetch('README.md?x=' + Math.random()).then(() => true, () => false)"), 'rete staccata: il sito si apre dalla copia salvata')
        ok('si apre anche senza internet' in await host.inner_text('#offok'), 'la home dice che il gioco è salvato sul telefono')
        await shot(host, 'off_home')
        # --- stanza senza internet ---
        await host.click('[data-act=hostlocal]'); await host.wait_for_timeout(300)
        ok(await host.evaluate("H.local && !H.peer && typeof Peer === 'undefined' && !H.status"), 'stanza creata senza PeerJS e senza avvisi di rete')
        ok(await host.locator('.roomcode').count() == 0 and await host.locator('[data-act=pair]').count() == 1, 'niente codice stanza: c\'è Collega un telefono')
        await shot(host, 'off_lobby')
        await anna.fill('#iname', 'Anna'); await ugo.fill('#iname', 'Ugo')
        await host.click('[data-act=pair]'); await anna.click('[data-act=qrjoin]'); await ugo.click('[data-act=qrjoin]')
        await until(host, "!!document.querySelector('.pairov .pqr svg')"); await until(anna, "!!document.querySelector('.pairov video')")
        await shot(host, 'off_pair_host'); await shot(anna, 'off_pair_scan')
        for pg, n in ((host, 'host'), (anna, 'giocatore')):
            ok(await pg.evaluate("document.documentElement.scrollWidth <= innerWidth && (() => { const o = document.querySelector('.pairov'); return o.scrollWidth <= o.clientWidth; })()"), n + ': nessun overflow orizzontale a 360 px')
        ok(await host.evaluate("(() => { const q = document.querySelector('.pqr svg').getBoundingClientRect(), v = document.querySelector('.pcam').getBoundingClientRect(); return q.top >= 0 && v.bottom <= innerHeight; })()"), 'host: QR e fotocamera insieme sullo schermo (360×640)')
        # un codice qualsiasi non confonde
        await anna.evaluate("(() => { const q = qrcode(0, 'L'); q.addData('https://esempio.it'); q.make(); window.__see = q.createSvgTag({ cellSize: 8, margin: 32 }); })()")
        ok(await until(anna, "document.querySelector('.pmsg').textContent.includes('non è il codice giusto')", 5), 'un QR sbagliato viene spiegato')
        t = time.time(); ok(await pair(host, anna), 'Anna entra coi due QR'); print('     collegamento in %.1f s' % (time.time() - t))
        ok(await anna.locator('.pairov').count() == 0 and 'sei dentro' in await anna.inner_text('#app'), 'la schermata si chiude da sola e Anna è in lobby')
        ok(await until(host, "document.querySelector('.pmsg').textContent.includes('Anna')", 5), 'host: dice chi è dentro e prepara il codice per il prossimo')
        # Ugo ci mette 40 secondi a farsi inquadrare
        ok(await pair(host, ugo, 40), 'Ugo entra anche facendosi inquadrare dopo 40 secondi')
        await shot(host, 'off_pair_next')
        await host.click('.pairov [data-pair=close]')
        ok(await host.evaluate("activeIds(H.S).length === 2 && !PAIR"), 'due giocatori collegati, schermata chiusa')
        ok(await host.evaluate("[...H.conns.values()].every(c => /typ host/.test(c.pc.remoteDescription.sdp) && !/\\.local /.test(c.pc.remoteDescription.sdp))"), 'nel QR c\'è l\'indirizzo vero (non .local)')
        # --- si gioca davvero, tutti i giochi, sempre senza rete ---
        await host.click('[data-act=drawstart]'); await host.wait_for_timeout(200)
        if await host.locator('[data-act=drawskip]').count(): await host.click('[data-act=drawskip]')
        for k in ['auction', 'time', 'geo', 'quiz', 'coco', 'feud', 'bomb']:
            await host.evaluate("k => { const S = H.S; S.game = null; S.gspin = null; H.sel = k; if (k === 'quiz') S.settings.quizSel = QUIZ.slice(0, 4).map(c => c.cat); commit(); }", k)
            if k == 'geo': ok(await host.locator('[data-chg=geoMode]').count() == 0 and 'foto dei luoghi' in await host.inner_text('.gamepick ~ .hint'), 'Dove siamo?: solo foto, spiegato all\'host')
            await host.evaluate("ACT.start()")
            r = await until(host, "H.S.game && H.S.game.phase !== 'loading' && H.S.game.phase !== 'error'", 10)
            r2 = r and await until(anna, "P.view.screen === '%s'" % k, 5) and await until(ugo, "P.view.screen === '%s'" % k, 5)
            ok(r2, f'{k}: parte e arriva ai due telefoni')
            if k in ('auction', 'time', 'geo'):
                ok(await host.evaluate("H.S.game.items.every(i => i.ek)"), f'{k}: tutte le immagini sono nel file')
                await anna.wait_for_timeout(300)
                ok(await anna.evaluate("[...document.querySelectorAll('#app img')].every(i => i.complete && i.naturalWidth > 0) && document.querySelectorAll('#app img').length > 0"), f'{k}: immagine visibile sul telefono')
                if k == 'geo': await shot(anna, 'off_geo')
        # una giocata vera: Asta
        await host.evaluate("H.S.game = null; H.sel = 'auction'; commit(); ACT.start()"); await until(anna, "P.view.screen === 'auction' && P.view.phase === 'guess'")
        await anna.fill('#aguess', '100000'); await anna.click('[data-act=aguess]')
        ok(await until(host, "Object.keys(H.S.game.guesses || {}).length === 1", 4), 'la risposta di Anna arriva all\'host')
        big = await host.evaluate("Math.max(...H.S.order.map(id => JSON.stringify({ t: 'view', v: viewFor(id) }).length))")
        ok(big < 60000, f'messaggi piccoli ({big} caratteri)')
        # --- Anna ricarica la pagina: rientra col QR ed è sempre lei ---
        await host.evaluate("H.S.players[P0 = H.S.order.find(id => H.S.players[id].name === 'Anna')].score = 7; commit()")
        await anna.reload(); 
        ok(await until(host, "!activeIds(H.S).includes(P0)", 30), 'Anna ricarica: l\'host la vede scollegata')
        ok('Scollegato il telefono di Anna' in (await host.inner_text('#app')).replace('\n', ' '), 'avviso con Ricollega sul telefono dell\'host')
        await shot(host, 'off_gone')
        await host.click('.notice [data-act=pair]'); await anna.click('[data-act=qrjoin]')
        ok(await pair(host, anna) and await host.evaluate("H.S.order.length === 2 && H.S.players[P0].connected && H.S.players[P0].score === 7"), 'rientra in partita con gli stessi punti')
        await host.click('.pairov [data-pair=close]')
        # --- l'host ricarica: riprende la stanza e ricollega ---
        await host.reload(); await host.wait_for_timeout(300)
        ok(await until(ugo, "!P.connected", 40) and await ugo.locator('.notice [data-act=qrjoin]').count() == 1, 'host ricaricato: il giocatore vede come rientrare')
        await shot(ugo, 'off_lost')
        await host.click('[data-act=resume]'); await host.wait_for_timeout(300)
        ok(await host.evaluate("H.local && H.S.order.length === 2 && H.S.game && H.S.game.type === 'auction'"), 'stanza ripresa senza internet, partita compresa')
        await host.click('.notice [data-act=pair]'); await ugo.click('.notice [data-act=qrjoin]')
        ok(await pair(host, ugo) and await ugo.evaluate("P.view.screen === 'auction'"), 'Ugo rientra col QR dentro la partita')
        await host.click('.pairov [data-pair=close]')
        # --- fotocamera negata, aggiornamento senza rete ---
        await anna.evaluate("window.__nocam = 1"); await anna.reload(); await anna.evaluate("window.__nocam = 1"); await anna.click('[data-act=qrjoin]')
        ok(await until(anna, "document.querySelector('.pairov').textContent.includes('Serve la fotocamera')", 5), 'fotocamera negata: spiegato')
        await anna.click('.pairov [data-pair=close]')
        await anna.evaluate("reloadFresh()"); await anna.wait_for_timeout(500)
        ok(await anna.evaluate("offlineReady()"), 'Aggiorna senza internet non cancella la copia salvata')
        ok(not ext, 'nessuna richiesta fuori dal sito: ' + ', '.join(sorted(set(u.split('/')[2] for u in ext))))
        ok(not errs, 'nessun errore JS ' + str(errs[:3]))
        await b.close()
        print('FALLITI:', len(fails)); sys.exit(1 if fails else 0)
asyncio.run(main())
