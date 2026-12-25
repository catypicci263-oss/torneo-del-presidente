"""Ritmo e punteggi dell'host (richieste dell'utente, 25 dicembre): 10 secondi all'ultimo che manca, risposta già messa
che parte da sola a tempo scaduto, partite corte di base, punteggi del Tabellone con − e + a prescindere dalla risposta.
Serve un server locale: python3 -m http.server 8765 dalla cartella del progetto."""
import asyncio, os, sys
from playwright.async_api import async_playwright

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
        await ctx.route('**/*', lambda r: r.continue_() if 'localhost' in r.request.url else r.abort())
        errs = []
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(URL)
        state = lambda js: pg.evaluate(js)
        shot = lambda n, full=False: pg.screenshot(path=os.path.join(SHOTS, n), full_page=full)
        async def tab(t): await pg.click(f'#tbar [data-tab={t}]'); await pg.wait_for_timeout(250)
        async def tolobby():
            await pg.click('[data-act=tolobby]')
            if await pg.locator('.modal').count(): await pg.click('.modal [data-m=y]')
            await pg.wait_for_timeout(150)
        async def until(js, ms=20000):
            for _ in range(ms // 200):
                if await state(js): return True
                await pg.wait_for_timeout(200)
            return False
        ok(await state("QUIZ.length === 36 && QUIZ.every(c => c.qs.length === 5 && c.qs.every(q => q.length === 2 && q[0] && q[1]))"), 'Tabellone: 36 categorie da 5 domande')
        ok(await state("(() => { const q = QUIZ.flatMap(c => c.qs.map(x => x[0])); return new Set(q).size === q.length; })()"), 'Tabellone: nessuna domanda ripetuta')
        d = await state("DEFAULT_SETTINGS")
        ok((d['auctionRounds'], d['auctionTimer'], d['geoRounds'], d['geoTimer'], d['cocoTarget'], d['feudRounds']) == (5, 30, 3, 90, 3, 3), 'partite corte già impostate')
        await pg.fill('#iname', 'Anna'); await pg.click('[data-act=prova]'); await pg.wait_for_timeout(400)
        await pg.evaluate("window.botMove = () => null; 0")
        bots = await state("H.S.order.filter(id => H.S.players[id].bot)")
        await tab('host')

        # ---------- Asta senza limite di tempo: la fretta fa comparire il timer ----------
        await pg.evaluate("H.sel='auction'; H.S.settings.auctionTimer = 0; commit()"); await pg.click('[data-act=start]')
        await until("H.S.game && H.S.game.phase === 'guess'"); await tab('me')
        await pg.fill('#aguess', '123456'); await pg.focus('#aguess')
        for bid in bots[:2]: await pg.evaluate(f"GAMES.auction.onAction(H.S, '{bid}', {{type: 'guess', v: 1000}}); commit()")
        ok(await state("!H.S.game.deadline && !H.S.game.rush"), 'ne mancano due: nessuna fretta')
        await pg.evaluate(f"GAMES.auction.onAction(H.S, '{bots[2]}', {{type: 'guess', v: 1000}}); commit()"); await pg.wait_for_timeout(300)
        left = await state("H.S.game.deadline - Date.now()")
        ok(8000 < left <= 10000, f'ne manca uno: restano 10 secondi ({round(left / 1000, 1)})')
        ok(await pg.locator('#atimer').count() == 1 and 'Manchi solo tu' in await pg.inner_text('#toast'), 'chi manca vede il timer e l\'avviso')
        ok(await state("document.activeElement && document.activeElement.id") == 'aguess', 'la tastiera non si chiude')
        await shot('rush_auction.png')
        await pg.evaluate("H.S.game.deadline = Date.now() + 1500; commit()")
        ok(await until("H.S.game.phase === 'reveal'", 6000), 'a tempo scaduto si va avanti')
        ok(await state("(H.S.game.results.find(r => r.pid === P.pid) || {}).guess") == 123456, "l'offerta già scritta parte da sola")
        await pg.wait_for_timeout(1500); await tab('host'); await pg.click('[data-act=hg][data-a=next]'); await pg.wait_for_timeout(200)
        ok(await state("!H.S.game.rush && !H.S.game.deadline"), 'round dopo: si riparte senza fretta')
        await tolobby()

        # ---------- Coco Rido ----------
        await pg.evaluate("H.sel='coco'; commit()"); await pg.click('[data-act=start]'); await pg.wait_for_timeout(200)
        sub = "GAMES.coco.onAction(H.S, '%s', {type: 'submit', cards: H.S.game.hands['%s'].slice(0, cocoNeed(H.S.game.black))}); commit()"
        for bid in bots: await pg.evaluate(sub % (bid, bid))
        ok(await state("H.S.game.rush && H.S.game.phase === 'play'"), 'Coco Rido: fretta anche qui')
        await tab('me'); ok(await pg.locator('#atimer').count() == 1, 'Coco Rido: timer sul telefono di chi manca')
        await shot('rush_coco.png')
        await pg.evaluate("H.S.game.deadline = Date.now() + 300; commit()")
        ok(await until("H.S.game.phase === 'judge'", 5000) and await state("H.S.game.reveal.length") == 3, 'Coco Rido: chi non sceglie salta, le altre carte arrivano all\'host')
        await tab('host'); await pg.click('[data-act=hg][data-a=pick] >> nth=0'); await pg.wait_for_timeout(100)
        await pg.click('[data-act=hg][data-a=next]'); await pg.wait_for_timeout(100)
        ok(await state("!H.S.game.deadline && !H.S.game.rush && H.S.game.phase === 'play'"), 'Coco Rido: round nuovo senza timer')
        await tolobby()

        # ---------- Tabellone: punteggi dell'host ----------
        await pg.evaluate("H.sel='quiz'; H.S.settings.quizSel=['Storia','Scienza','Calcio']; commit()"); await pg.click('[data-act=start]'); await pg.wait_for_timeout(200)
        ok(await pg.locator('.qscores li').count() == 4, 'punteggi di tutti in vista già nel tabellone')
        await shot('qscore_board.png', True)
        b2 = bots[1]; sc = lambda i: state(f"H.S.players['{i}'].score")
        await pg.click(f'.qscores [data-a=plus][data-id="{b2}"]'); ok(await sc(b2) == 100, 'prima di ogni domanda: + dà 100')
        await pg.click('.board [data-a=pick][data-c="0"][data-v="3"]'); await pg.wait_for_timeout(150)
        ok(await pg.inner_text('.qsteps .on') == '400', 'domanda da 400: il passo diventa 400')
        await pg.click(f'.qscores [data-a=plus][data-id="{b2}"]'); ok(await sc(b2) == 500, 'punti a chi non ha il turno')
        await shot('qscore_q.png', True)
        await pg.click('[data-a=wrong]'); await pg.wait_for_timeout(150)
        ok(await state("H.S.game.phase") == 'rev' and 'punti dati dall\'host' in await pg.inner_text('#app'), 'il risultato mostra anche i punti dati a mano')
        pk = await state("H.S.game.picker"); ok(await sc(pk) == (100 if pk == b2 else -400) or pk == b2, 'Sbagliata toglie i punti a chi ha il turno')
        await pg.click('.qsteps [data-v="200"]'); await pg.click(f'.qscores [data-a=minus][data-id="{b2}"]')
        ok(await sc(b2) == (500 if pk != b2 else 100) - 200, 'dopo la risposta: − toglie il passo scelto (200)')
        ok(await state("document.documentElement.scrollWidth <= innerWidth"), 'niente overflow')
        v = await state("JSON.stringify(viewFor(P.pid))"); a = await state("Quiz.q(H.S.game).ans")
        ok(a not in v, 'la risposta resta nascosta ai giocatori')
        await tolobby()
        # a squadre: i punti vanno alla squadra
        await pg.evaluate("H.S.mode='teams'; H.S.nTeams=2; commit()"); await pg.click('[data-act=drawstart]'); await pg.wait_for_timeout(200); await pg.click('[data-act=drawskip]'); await pg.wait_for_timeout(150)
        await pg.evaluate("H.sel='quiz'; commit()"); await pg.click('[data-act=start]'); await pg.wait_for_timeout(200)
        await pg.click('.qsteps [data-v="300"]'); await pg.click('.qscores [data-a=plus][data-id="T1"]')
        ok(await pg.locator('.qscores li').count() == 2 and await state("teamScore(H.S, H.S.teams[1])") == 300, 'a squadre: − e + sulla squadra')
        ok(not errs, 'nessun errore JS: ' + '; '.join(errs))
        print('FALLITI:', fails or 'nessuno')
        await b.close()
        if fails: sys.exit(1)

asyncio.run(main())
