"""Suoni, vibrazioni, coriandoli, reazioni e frasi a chi perde (richieste dell'utente, 21 dicembre).
Modalità prova con i bot; suoni e vibrazioni vengono contati (SND e navigator.vibrate finti).
Serve un server locale: python3 -m http.server 8765 dalla cartella del progetto."""
import asyncio, os, sys
from playwright.async_api import async_playwright

SHOTS = sys.argv[1] if len(sys.argv) > 1 else '.'
URL = 'http://localhost:8765/index.html'
SPY = """
window.__vib = []; Object.defineProperty(navigator, 'vibrate', { value: p => { window.__vib.push(JSON.stringify(p)); return true; }, configurable: true });
window.__snd = {};
"""

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        fails = []
        def ok(cond, msg):
            print(('OK   ' if cond else 'FAIL ') + msg)
            if not cond: fails.append(msg)
        ctx = await b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
        await ctx.route('**/*', lambda r: r.continue_() if 'localhost' in r.request.url else r.abort())
        await ctx.add_init_script(SPY)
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
        ok(await pg.locator('#fab').is_hidden(), 'home: niente bottone reazioni')
        await pg.fill('#iname', 'Anna'); await pg.click('[data-act=prova]'); await pg.wait_for_timeout(400)
        # conta i suoni
        # (il "; 0" in fondo serve: se l'ultima espressione è una funzione, Playwright la chiama)
        await pg.evaluate("for (const k of Object.keys(SND)) { const f = SND[k]; SND[k] = (...a) => { __snd[k] = (__snd[k] || 0) + 1; return f(...a); }; } 0")
        snd = lambda k: state(f"__snd['{k}'] || 0")
        vib = lambda: state("__vib.slice()")
        ok(await pg.locator('#fab').is_visible(), 'in stanza: bottone reazioni in basso a destra')

        # ---------- ruota dei giochi: clic e arrivo ----------
        await tab('host')
        await pg.click('[data-act=gspin]')
        ok(await until("H.S.gspin && H.S.gspin.landed", 12000), 'la ruota dei giochi gira e si ferma')
        await pg.wait_for_timeout(600)
        ok(await snd('click') >= 5, f'ruota: un clic per ogni spicchio ({await snd("click")})')
        ok(await snd('stop') == 1, 'ruota: suono di arrivo una volta sola')

        # ---------- reazioni ----------
        await pg.click('#fab .fabbtn'); await pg.wait_for_timeout(150)
        ok(await pg.locator('#fab.open .tray [data-act=react]').count() == 5, 'reazioni: 5 bottoni')
        await shot('fx_tray.png')
        await pg.click('#fab [data-act=react][data-k=ahah]'); await pg.wait_for_timeout(200)
        ok(await pg.locator('.rbub').count() == 1 and "L'host" in await pg.inner_text('.rbub'), "reazione dell'host: compare col nome")
        ok(await state("document.getElementById('fab').classList.contains('open')"), 'dopo la reazione il menu resta aperto')
        await pg.wait_for_timeout(400); await pg.click('#fab [data-act=react][data-k=cuore]'); await pg.wait_for_timeout(200); ok(await pg.locator('.rbub').count() >= 2, 'se ne mandano altre di fila')
        await pg.click('#fab .fabbtn'); await pg.wait_for_timeout(100); ok(not await state("document.getElementById('fab').classList.contains('open')"), 'si chiude dalla faccina')
        await pg.click('#fab .fabbtn'); await pg.mouse.click(20, 300); await pg.wait_for_timeout(100); ok(not await state("document.getElementById('fab').classList.contains('open')"), 'o toccando fuori')
        await pg.evaluate("document.querySelectorAll('.rbub').forEach(e => e.remove()); 0")
        await pg.evaluate("hostReact(P.pid, 'fuoco'); hostReact(P.pid, 'fuoco'); hostReact(P.pid, 'nonesiste'); hostOnMsg({pid: 'nessuno'}, {t: 'react', k: 'wow'})")
        await pg.wait_for_timeout(100)
        ok(await pg.locator('.rbub').count() == 1, 'reazioni: niente raffiche, valori non validi e sconosciuti ignorati')
        # il messaggio che arriva ai giocatori
        await pg.evaluate("playerOnMsg({t: 'react', k: 'cuore', name: '<b>x</b>'})"); await pg.wait_for_timeout(100)
        ok(await pg.locator('.rbub b b').count() == 0 and await pg.locator('.rbub', has_text='<b>x</b>').count() == 1, 'nome della reazione passato da esc()')
        await shot('fx_react.png')

        # ---------- suoni e vibrazioni spenti ----------
        await pg.click('#fab .fabbtn'); await pg.click('#fab [data-act=sndtoggle]'); await pg.wait_for_timeout(150)
        ok(await state("FX.on") is False and await state("sget('ph_snd')") == '0', 'bottone audio: spento e ricordato sul telefono')
        ok(await pg.locator('#fab [data-act=sndtoggle] svg').inner_html() != '' and 'spenti' in await pg.inner_text('#toast'), 'bottone audio: avviso')
        n0 = len(await vib()); await pg.evaluate("buzz([100])")
        ok(len(await vib()) == n0, 'spento: niente vibrazioni')
        await pg.click('#fab [data-act=sndtoggle]'); await pg.wait_for_timeout(100)
        ok(await state("FX.on") is True, 'bottone audio: riacceso')
        await pg.evaluate("document.getElementById('fab').classList.remove('open')")

        # ---------- Asta: tocca a te, timer, chi perde il round ----------
        await pg.evaluate("window.botMove = () => null")   # i bot rispondono quando lo dice il test
        await pg.evaluate("H.sel='auction'; H.S.settings.auctionTimer = 30; commit()"); await pg.wait_for_timeout(100)
        await pg.click('[data-act=start]'); await until("H.S.game && H.S.game.phase === 'guess'")
        await tab('me'); await pg.wait_for_timeout(300)
        ok('[70,60,70]' in await vib(), 'vibrazione: tocca a te (nuovo round)')
        await pg.wait_for_timeout(400)
        ok(await state("(() => { const f = document.getElementById('fab').getBoundingClientRect(); return [...document.querySelectorAll('.btn.sticky, .scores')].filter(e => getComputedStyle(e).position === 'fixed' && getComputedStyle(e).display !== 'none').every(e => f.bottom <= e.getBoundingClientRect().top + 1); })()"), 'il bottone reazioni sta sopra il bottone principale e la barra dei punti')
        await shot('fx_auction.png')
        # 10 secondi alla fine
        await pg.evaluate("H.S.game.deadline = Date.now() + 10400; commit()"); await pg.wait_for_timeout(1700)
        ok(await snd('tick') >= 1, f'timer: tic negli ultimi 10 secondi ({await snd("tick")})')
        ok('[260]' in await vib(), 'vibrazione: mancano 10 secondi e non ho risposto')
        await pg.evaluate("H.S.game.deadline = null; H.S.game.timer = 0; commit()")
        # tutti rispondono: io lontanissimo, i bot vicini
        price = await state("H.S.game.items[0].p")
        bots = await state("H.S.order.filter(id => H.S.players[id].bot)")
        for i, bid in enumerate(bots):
            await pg.evaluate(f"GAMES.auction.onAction(H.S, '{bid}', {{type: 'guess', v: {int(price * (1 + 0.02 * (i + 1)))}}}); commit()")
        await pg.evaluate("GAMES.auction.onAction(H.S, P.pid, {type: 'guess', v: 1}); commit()"); await pg.wait_for_timeout(400)
        ok(await state("H.S.game.phase") == 'reveal', 'rivelazione')
        ok(await pg.locator('.roast').count() == 1 and 'Anna' in await pg.inner_text('.roast'), "chi perde il round: compare la frase col suo nome: " + (await pg.inner_text('.roast') if await pg.locator('.roast').count() else ''))
        await shot('fx_roast.png')
        ok('[550]' in await vib(), 'vibrazione: ho perso il round')
        others = await state("JSON.stringify(H.S.order.filter(id => id !== P.pid).map(id => viewFor(id).roast || null))")
        ok(others == '[null,null,null]', 'la frase arriva solo a chi perde')
        await pg.wait_for_timeout(1400)
        ok(await pg.locator('.roast').count() == 0, 'la frase poi sparisce')
        await pg.evaluate("commit()"); await pg.wait_for_timeout(300)
        ok(await pg.locator('.roast').count() == 0, 'la stessa frase non ricompare a ogni aggiornamento')
        # round 2: vinco io
        await tab('host'); await pg.click('[data-act=hg][data-a=next]'); await tab('me'); await pg.wait_for_timeout(200)
        price = await state("H.S.game.items[1].p")
        await pg.evaluate(f"GAMES.auction.onAction(H.S, P.pid, {{type: 'guess', v: {price}}}); commit()")
        for i, bid in enumerate(bots):
            await pg.evaluate(f"GAMES.auction.onAction(H.S, '{bid}', {{type: 'guess', v: {int(price * (3 + i))}}}); commit()")
        await pg.wait_for_timeout(400)
        ok('[40,50,40,50,140]' in await vib(), 'vibrazione: ho vinto il round')
        ok(await state("!viewFor(P.pid).roast"), 'chi vince non riceve la frase')
        await tab('host'); await tolobby()

        # ---------- Tabellone: risposta sbagliata = round perso; fine gioco: ultimo in classifica e coriandoli ----------
        await pg.evaluate("H.sel='quiz'; H.S.settings.quizSel=['Storia','Videogiochi','Sanremo']; commit()"); await pg.click('[data-act=start]')
        await pg.evaluate("H.S.game.picker = P.pid; commit()")
        await pg.click('.board [data-act=hg][data-a=pick] >> nth=0'); await pg.wait_for_timeout(150)
        await pg.click('[data-act=hg][data-a=wrong]'); await pg.wait_for_timeout(300)
        ok(await state("!!viewFor(P.pid).roast") and await state("viewFor(P.pid).roast.t.startsWith('Anna')"), 'Tabellone: risposta sbagliata, frase a chi ha sbagliato')
        await tab('me'); await pg.wait_for_timeout(300)
        ok(await pg.locator('.roast').count() == 1, 'Tabellone: la vedo sul mio telefono')
        await pg.wait_for_timeout(1400)
        await tab('host')
        await pg.evaluate("for (const id of H.S.order) H.S.players[id].score = id === P.pid ? -500 : 300; commit()")
        await tab('me'); await pg.wait_for_timeout(100)
        await pg.evaluate("GAMES.quiz.hostAction(H.S, 'end'); commit()"); await pg.wait_for_timeout(250)
        ok(await pg.locator('.confetti').count() == 1, 'fine gioco: coriandoli')
        r = await state("viewFor(P.pid).roast")
        ok(bool(r) and r['t'].startswith('Anna'), 'fine gioco: frase all\'ultimo in classifica: ' + (r['t'] if r else '-'))
        ok(await pg.locator('.roast').count() == 1, 'fine gioco: la vedo sul mio telefono')
        await shot('fx_over.png')
        await pg.wait_for_timeout(1400)
        await tab('host'); await tolobby()

        # ---------- Bomba: miccia che accelera ed esplosione ----------
        await pg.evaluate("GAMES.bomb.start(H.S); H.S.game.holder = P.pid; H.S.game.deadline = Date.now() + 4000; commit()")
        await tab('me'); f0 = await snd('fuse'); await pg.wait_for_timeout(1500)
        f1 = await snd('fuse'); await pg.wait_for_timeout(1500); f2 = await snd('fuse')
        ok(f1 - f0 >= 3, f'bomba: la miccia fa tic ({f1 - f0} in 1,5 s)')
        ok(f2 - f1 > f1 - f0, f'bomba: accelera verso lo scoppio ({f1 - f0} poi {f2 - f1})')
        ok(await until("H.S.game.last && H.S.game.last.boom", 4000), 'bomba: esplode')
        await pg.wait_for_timeout(300)
        ok(await snd('boom') == 1, 'bomba: suono dello scoppio, una volta')
        ok(await state("!!viewFor(P.pid).roast"), 'bomba: a chi è esplosa arriva la frase')

        await pg.wait_for_timeout(1500)
        await tab('host'); await tolobby()

        # ---------- rigiocare lo stesso gioco senza ricaricare: gli effetti ripartono ----------
        await pg.evaluate("H.sel='auction'; H.S.settings.auctionTimer = 0; commit()"); await pg.wait_for_timeout(100)
        await pg.click('[data-act=start]'); await until("H.S.game && H.S.game.phase === 'guess'")
        await pg.evaluate("__vib.length = 0")
        price = await state("H.S.game.items[0].p")
        await pg.evaluate(f"GAMES.auction.onAction(H.S, P.pid, {{type: 'guess', v: {price}}}); commit()")
        for i, bid in enumerate(bots):
            await pg.evaluate(f"GAMES.auction.onAction(H.S, '{bid}', {{type: 'guess', v: {int(price * (3 + i))}}}); commit()")
        await pg.wait_for_timeout(400)
        ok('[40,50,40,50,140]' in await vib(), 'seconda partita allo stesso gioco: la vibrazione della vittoria funziona ancora')

        # ---------- iPhone: niente vibrate(), al suo posto suono e bordo che lampeggia ----------
        await pg.evaluate("Object.defineProperty(navigator, 'vibrate', { value: undefined, configurable: true }); window.__tone = 0; const t0 = fxTone; window.fxTone = (...a) => { __tone++; return t0(...a); }; 0")
        for k in ['turn', 'hurry', 'win', 'lose']:
            await pg.evaluate(f"__tone = 0; buzz('{k}')")
            ok(await pg.locator('.flash').count() == 1 and await state('__tone') >= 2, f'iPhone: avviso "{k}" con suono e lampo')
            if k == 'win': await pg.wait_for_timeout(120); await shot('fx_flash.png')
        await pg.wait_for_timeout(1200)
        ok(await pg.locator('.flash').count() == 0, 'iPhone: il lampo sparisce da solo')
        await pg.evaluate("FX.on = false; buzz('turn')")
        ok(await pg.locator('.flash').count() == 0, 'iPhone: con audio spento niente avviso')
        await pg.evaluate("FX.on = true")
        await pg.click('#fab .fabbtn'); await pg.wait_for_timeout(100)
        ok(await state("document.getElementById('fab').classList.contains('open')"), 'iPhone: il tic sui bottoni non chiude il vassoio')

        ok(not errs, 'nessun errore JS: ' + '; '.join(errs))
        print('FALLITI:', fails or 'nessuno')
        await b.close()
        if fails: sys.exit(1)

asyncio.run(main())
