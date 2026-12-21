"""Simulazione del torneo e dello spareggio (La bomba di parole) in modalità prova con i bot.
Serve un server locale: python3 -m http.server 8765 dalla cartella del progetto."""
import asyncio, json, os, sys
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
        ctx = await b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
        async def route(r):
            u = r.request.url
            if 'localhost' in u or 'fonts.g' in u: await r.continue_()
            elif 'wikipedia.org/w/api.php' in u: await r.fulfill(body=wiki_answer(u), content_type='application/json')
            elif 'upload.wikimedia' in u: await r.fulfill(path=os.path.join(FIX, 'photo.jpg'), content_type='image/jpeg')
            else: await r.abort()
        await ctx.route('**/*', route)
        errs, fails = [], []
        pg = await ctx.new_page()
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(URL)
        def ok(cond, msg):
            print(('OK   ' if cond else 'FAIL ') + msg)
            if not cond: fails.append(msg)
        shot = lambda n, full=True: pg.screenshot(path=os.path.join(SHOTS, n), full_page=full)
        st = lambda js: pg.evaluate(js)
        async def tab(t): await pg.tap(f'#tbar [data-tab={t}]'); await pg.wait_for_timeout(150)
        async def until(js, ms=20000):
            for _ in range(ms // 200):
                if await st(js): return True
                await pg.wait_for_timeout(200)
            return False

        await pg.fill('#iname', 'Anna'); await pg.tap('[data-act=prova]'); await pg.wait_for_timeout(300)
        await tab('host')
        await st("H.S.settings.quizSel = ['Storia', 'Videogiochi', 'Calcio']")
        ids = await st('H.S.order')  # Anna, Gino, Pina, Tito
        # punteggi per gioco: (Anna, Gino, Pina, Tito) -> alla fine Anna e Gino pari in testa
        plan = [(9, 5, 1, 0), (2, 8, 5, 5), (7, 3, 1, 0), (5, 5, 1, 0), (5, 4, 1, 0), (3, 3, 1, 0)]
        expected = {i: 0 for i in ids}
        seen = []
        for gi, sc in enumerate(plan):
            await pg.tap('[data-act=gspin]')
            ok(await until('H.sel !== null', 8000), 'ruota dei giochi: gioco %d' % (gi + 1))
            k = await st('H.sel'); ok(k not in seen and k != 'bomb', 'gioco nuovo: ' + k); seen.append(k)
            await pg.tap('[data-act=start]'); await pg.wait_for_timeout(300)
            await st('''(sc) => { const S = H.S; S.order.forEach((id, i) => S.players[id].score = sc[i]); S.game.phase = 'over'; commit(); }'''.replace('(sc)', '((sc)') + ')(%s)' % json.dumps(list(sc)))
            await pg.wait_for_timeout(200)
            # punti torneo attesi: N - posizione + 1, a pari punti stessa posizione
            for i, x in enumerate(sc):
                expected[ids[i]] += 4 - sum(1 for y in sc if y > x)
            got = await st('H.S.tour.pts')
            ok(all(got[i] == expected[i] for i in ids), 'punti torneo dopo %s: %s' % (k, [got[i] for i in ids]))
            if gi == 1: await shot('t_over.png')
            if gi < len(plan) - 1:
                ok(await pg.locator('[data-act=nextgame]').count() == 1, 'bottone ruota del prossimo gioco')
                await pg.tap('[data-act=tolobby]'); await pg.wait_for_timeout(150)
        ok(await st('tourComplete(H.S)') and await st('H.S.tour.champion') is None, 'torneo finito con pareggio in testa')
        await pg.tap('[data-act=tolobby]'); await pg.wait_for_timeout(200)
        ok('Pareggio in testa tra' in await pg.inner_text('#app'), "l'host vede lo spareggio")
        await shot('t_tie_host.png')
        await pg.select_option('[data-chg=bombLives]', '1')
        await tab('me'); ok('spareggio' in (await pg.inner_text('#app')).lower(), 'i giocatori vedono lo spareggio'); await tab('host')
        await pg.tap('[data-act=tbstart]'); await pg.wait_for_timeout(200)
        ok(await st('H.S.game.players.length') == 2, 'allo spareggio giocano solo i 2 pareggiati')
        ok(await st('H.S.game.secs') == 15, 'il primo turno ha 15 secondi')
        await tab('me')
        if not await st('H.S.game.holder === P.pid'):
            ok(await until('H.S.game.holder === P.pid', 9000), 'la bomba passa a me')
        pr = await st('H.S.game.prompt')
        await pg.fill('#bword', 'zzzz' + pr); await pg.tap('[data-act=bsend]'); await pg.wait_for_timeout(250)
        ok('non inizia con' in await pg.inner_text('#berr'), 'parola sbagliata rifiutata, posso riprovare')
        await pg.fill('#bword', pr + 'xqzw'); await pg.press('#bword', 'Enter'); await pg.wait_for_timeout(250)
        ok('non è nel dizionario' in await pg.inner_text('#berr'), 'parola inesistente rifiutata')
        await shot('t_bomb_me.png', False)
        word = await st("dict().byPre[H.S.game.prompt][0]")
        turn = await st('H.S.game.turn')
        await pg.fill('#bword', word); await pg.press('#bword', 'Enter'); await pg.wait_for_timeout(250)
        ok(await st('H.S.game.turn') == turn + 1 and await st('H.S.game.secs') < 15, 'parola valida: la bomba passa e il tempo scende')
        # ora aspetto che torni a me e la lascio esplodere (1 vita); se il bot sbaglia prima, vinco io
        ok(await until('H.S.game.holder === P.pid || H.S.game.phase === "over"', 15000), 'la bomba torna a me')
        await shot('t_bomb_spect.png', False)
        ok(await until('H.S.game.phase === "over"', 20000), 'la bomba esplode e lo spareggio finisce')
        champ = await st('H.S.players[H.S.tour.champion]?.name')
        ok(champ in ('Gino', 'Anna'), 'campione del torneo: ' + str(champ))
        await tab('host'); await pg.tap('[data-act=tolobby]'); await pg.wait_for_timeout(200)
        ok('Vince il Torneo del Presidente' in await pg.inner_text('#app'), 'vincitore in lobby')
        await shot('t_champ.png')
        await tab('me'); ok(champ in await pg.inner_text('.champ'), 'il giocatore vede il vincitore'); await tab('host')

        # --- a squadre: scelta del campione per lo spareggio ---
        await pg.tap('[data-act=newtour]'); await pg.tap('.modal [data-m=y]'); await pg.wait_for_timeout(150)
        await pg.tap('[data-act=setmode][data-m=teams]'); await pg.tap('[data-act=drawstart]'); await pg.wait_for_timeout(300); await pg.tap('[data-act=drawskip]')
        await st("H.S.tour.played = tourGames().slice(); H.S.tour.pts = { T0: 7, T1: 7 }; commit()")
        await pg.wait_for_timeout(200)
        await pg.tap('[data-act=tbteam][data-m=champ]'); await pg.wait_for_timeout(100)
        ok(await pg.is_disabled('[data-act=tbstart]'), 'serve scegliere i campioni')
        for t in ['T0', 'T1']: await pg.locator('[data-act=tbchamp][data-t=%s]' % t).first.tap(); await pg.wait_for_timeout(100)
        await shot('t_teams_champ.png')
        await pg.tap('[data-act=tbstart]'); await pg.wait_for_timeout(200)
        ok(await st('H.S.game.players.length') == 2 and await st('new Set(Object.values(H.S.game.ent)).size') == 2, 'un campione per squadra')
        ok(await pg.evaluate('document.documentElement.scrollWidth') <= 390, 'niente overflow orizzontale')
        ok(not errs, 'nessun errore JS ' + str(errs))
        await b.close()
        sys.exit(1 if fails else 0)

asyncio.run(main())
