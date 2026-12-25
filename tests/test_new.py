"""Simulazione: ruota (tutti contro tutti e squadre), Il Tabellone, Dove siamo?, Che anno è?
Serve un server locale: python3 -m http.server 8765 dalla cartella del progetto.
Wikipedia, mappa e foto sono simulate con i file in tests/fixtures."""
import asyncio, json, os, re, sys
from urllib.parse import urlparse, parse_qs
from playwright.async_api import async_playwright

HERE = os.path.dirname(__file__)
MOCK = open(os.path.join(HERE, 'mockpeer.js')).read()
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
            elif 'peerjs' in u: await r.fulfill(body=MOCK, content_type='application/javascript')
            elif 'wikipedia.org/w/api.php' in u: await r.fulfill(body=wiki_answer(u), content_type='application/json')
            elif 'upload.wikimedia' in u: await r.fulfill(path=os.path.join(FIX, 'photo.jpg'), content_type='image/jpeg')
            else: await r.abort()
        await ctx.route('**/*', route)
        # la libreria di rete ora sta accanto alla pagina (vendor/): anche lì si usa quella finta
        await ctx.route('**/vendor/peerjs.min.js', lambda r: r.fulfill(body=MOCK, content_type='application/javascript'))
        errs = []
        async def newpage(url=URL):
            pg = await ctx.new_page()
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.on('dialog', lambda d: asyncio.ensure_future(d.accept()))
            await pg.goto(url); return pg
        async def shot(pg, name, full=True): await pg.screenshot(path=os.path.join(SHOTS, name), full_page=full)
        async def overflow(pg): return await pg.evaluate('document.documentElement.scrollWidth')
        ok = lambda cond, msg: print(('OK   ' if cond else 'FAIL ') + msg)

        host = await newpage()
        await host.tap('[data-act=host]'); await host.wait_for_timeout(300)
        code = (await host.inner_text('.code')).strip()
        ok(re.fullmatch('[A-Z]{4}', code) is not None, 'codice stanza ' + code)
        pls = []
        for n in ['Anna', 'Bea', 'Carlo', 'Dario']:
            pg = await newpage(URL + '?r=' + code)
            await pg.fill('#iname', n); await pg.tap('[data-act=join]'); pls.append(pg)
        await host.wait_for_timeout(500)
        await shot(host, 'n_host_lobby.png'); await shot(pls[0], 'n_player_lobby.png')

        # --- ruota: tutti contro tutti ---
        await host.tap('[data-act=drawstart]'); await host.wait_for_timeout(1500)
        await shot(host, 'n_wheel_host.png', False); await shot(pls[1], 'n_wheel_player.png', False)
        await host.tap('[data-act=drawskip]'); await host.wait_for_timeout(300)
        order = await host.inner_text('.order')
        ok(all(n in order for n in ['Anna', 'Bea', 'Carlo', 'Dario']), 'ordine estratto: ' + ' '.join(order.split()))
        await shot(pls[0], 'n_order_player.png')

        # --- ruota: squadre (animazione completa) ---
        await host.tap('[data-act=setmode][data-m=teams]'); await host.wait_for_timeout(200)
        ok(await host.is_disabled('[data-act=gspin]'), 'ruota dei giochi bloccata finché non ci sono le squadre')
        await host.tap('[data-act=drawstart]')
        await host.wait_for_timeout(4000)
        await shot(pls[2], 'n_wheel_team_landed.png', False)
        await host.wait_for_timeout(5 * 5100)
        teams = await host.eval_on_selector_all('.team', 'els => els.map(e => e.querySelectorAll("li:not(.empty)").length)')
        ok(teams == [2, 2], 'squadre bilanciate ' + str(teams))
        await shot(host, 'n_teams_host.png'); await shot(pls[0], 'n_teams_player.png')

        # --- ruota dei giochi ---
        await host.tap('[data-act=gspin]'); await host.wait_for_timeout(1200)
        ok('Quale gioco esce?' in await pls[0].inner_text('#app'), 'i giocatori vedono la ruota dei giochi')
        await host.wait_for_timeout(3200)
        sel = await host.evaluate('H.sel')
        ok(sel in ['coco', 'quiz', 'auction', 'geo', 'time', 'feud'] and 'Si gioca a' in await host.inner_text('#app'), 'la ruota sceglie il gioco: ' + str(sel))
        await shot(host, 'n_gwheel_host.png'); await shot(pls[0], 'n_gwheel_player.png', False)
        ok(await host.locator('[data-act=selgame]').count() == 0, "l'host non può scegliere il gioco a mano")

        # --- Il Tabellone: a turni, risposta a voce, giudica l'host ---
        await host.evaluate("H.sel='quiz'; commit()")
        ok(await host.locator('.qchip').count() >= 30, 'Tabellone: elenco di categorie da scegliere')
        ok(await host.locator('[data-act=start]').is_disabled(), 'Tabellone: senza categorie non si parte')
        for nm in ['Rap: nomi veri', 'Videogiochi', 'Cinema italiano']:
            await host.locator('.qchip', has_text=nm).first.tap(); await host.wait_for_timeout(120)
        ok(await host.locator('.qchip.on').count() == 3 and not await host.locator('[data-act=start]').is_disabled(), 'Tabellone: scelte 3 categorie, si può partire')
        await host.tap('[data-act=start]'); await host.wait_for_timeout(500)
        cats = await host.evaluate("H.S.game.cats.map(c => c.name)")
        ok(cats == ['Rap: nomi veri', 'Videogiochi', 'Cinema italiano'], 'Tabellone: il tabellone usa le categorie scelte ' + str(cats))
        async def turn():
            pid = await host.evaluate('H.S.game.picker')
            name = await host.evaluate('H.S.players[H.S.game.picker].name')
            pg = pls[['Anna', 'Bea', 'Carlo', 'Dario'].index(name)]
            return pid, name, pg
        pid, name, picker = await turn()
        first = await host.evaluate('H.S.order.find(id => H.S.players[id].connected)')
        ok(pid == first, 'il primo turno è del primo in ordine: ' + name)
        others = [x for x in pls if x is not picker]
        ok(all([await x.locator('.board button.cell').count() == 0 for x in pls]), 'nessun giocatore può toccare il tabellone, nemmeno chi ha il turno')
        ok(all([await x.locator('.board.locked').count() == 1 for x in pls]), 'i giocatori vedono il tabellone bloccato')
        ok("ad alta voce" in await picker.inner_text('#app'), 'chi ha il turno sa che deve dire la casella a voce')
        await picker.evaluate("sendAct({ type: 'pick', c: 0, v: 0 })"); await host.wait_for_timeout(300)
        ok(await host.evaluate("H.S.game.phase") == 'pick', 'se un giocatore prova a mandare la scelta, l\'host la ignora')
        ok(await host.locator('.board button.cell').count() > 0 and name in await host.inner_text('#app'), "l'host ha il tabellone attivo e sa di chi è il turno")
        await shot(picker, 'n_quiz_board.png'); await shot(host, 'n_quiz_host_board.png')
        await host.tap('.board button.cell >> nth=2'); await host.wait_for_timeout(400)
        ans = await host.evaluate('Quiz.q(H.S.game).ans')
        texts = [await x.inner_text('#app') for x in pls]
        ok(all(ans not in t for t in texts), 'i giocatori non vedono la risposta')
        ok(ans in await host.inner_text('#app'), "l'host vede la risposta")
        ok(all([await x.locator('[data-act=qbuzz],[data-act=qans]').count() == 0 for x in pls]), 'niente pulsante Prenoto né risposte multiple')
        ok('Tocca a te' in await picker.inner_text('#app') and ('Risponde ' + name) in await others[0].inner_text('#app'), 'risponde solo chi ha il turno')
        await picker.tap('[data-act=luck]'); await host.wait_for_timeout(300)
        await shot(picker, 'n_quiz_q.png'); await shot(others[0], 'n_quiz_q_other.png'); await shot(host, 'n_quiz_host_q.png')
        ok('rischia' in await host.inner_text('#app'), "l'host vede che rischia")
        val = await host.evaluate('Quiz.q(H.S.game).v')
        await host.tap('[data-act=hg][data-a=wrong]'); await host.wait_for_timeout(300)
        ok(await host.evaluate('H.S.players["%s"].score' % pid) == -2 * val, 'sbagliata con fortuna: −doppio')
        await shot(picker, 'n_quiz_rev.png'); await shot(host, 'n_quiz_host_rev.png')
        ok(ans not in await picker.inner_text('#app'), 'anche dopo, la risposta non compare ai giocatori')
        await host.tap('[data-act=hg][data-a=next]'); await host.wait_for_timeout(300)
        pid2, name2, picker2 = await turn()
        i1 = await host.evaluate('H.S.order.indexOf("%s")' % pid)
        ok(await host.evaluate('H.S.order[%d]' % (i1 + 1)) == pid2, 'il turno passa al giocatore dopo: ' + name2)
        await host.tap('.board button.cell >> nth=0'); await host.wait_for_timeout(300)
        val2 = await host.evaluate('Quiz.q(H.S.game).v')
        await host.tap('[data-act=hg][data-a=right]'); await host.wait_for_timeout(300)
        ok(await host.evaluate('H.S.players["%s"].score' % pid2) == val2, 'giusta: punti della casella')
        await host.tap('[data-act=hg][data-a=next]'); await host.wait_for_timeout(300)
        await host.tap('[data-act=hg][data-a=end]'); await host.wait_for_timeout(200)
        ok(await host.is_visible('.modal'), 'conferma dentro la pagina')
        await host.tap('.modal [data-m=y]'); await host.wait_for_timeout(400)
        await shot(pls[1], 'n_quiz_over.png')
        ok('vince' in await pls[1].inner_text('#app'), 'classifica finale a squadre')
        await host.tap('[data-act=tolobby]'); await host.wait_for_timeout(200)

        # --- Dove siamo? ---
        await host.evaluate("H.sel='geo'; commit()"); await host.select_option('[data-chg=geoRounds]', '3'); await host.select_option('[data-chg=geoTimer]', '0')
        await host.tap('[data-act=start]'); await host.wait_for_timeout(1500)
        await pls[0].wait_for_selector('.wmap', timeout=5000)
        await pls[0].wait_for_timeout(400)
        await shot(pls[0], 'n_geo_guess.png', False)
        for i, pg in enumerate(pls):
            box = await pg.locator('.mapslot').bounding_box()
            await pg.mouse.click(box['x'] + box['width'] * (0.3 + 0.1 * i), box['y'] + box['height'] * 0.4)
            await pg.wait_for_timeout(150)
            await pg.tap('[data-act=rgsend]'); await pg.wait_for_timeout(150)
        await host.wait_for_timeout(1500)
        await shot(pls[1], 'n_geo_reveal.png'); await shot(host, 'n_geo_host_reveal.png')
        ok('Eravamo a' in await pls[1].inner_text('#app'), 'rivelazione di Dove siamo?')
        ok(await pls[1].locator('.wm-pin').count() >= 5, 'segnaposto di tutti sulla mappa')
        await host.tap('[data-act=tolobby]'); await host.tap('.modal [data-m=y]'); await host.wait_for_timeout(200)

        # --- Che anno è? (anno + luogo, 5 foto, punti come il sito, niente tenta la fortuna) ---
        await host.evaluate("H.sel='time'; commit()"); await host.select_option('[data-chg=timeTimer]', '0')
        ok(await host.locator('[data-chg=timeRounds]').count() == 0, 'Che anno è?: niente scelta del numero di foto (sono 5)')
        await host.tap('[data-act=start]'); await host.wait_for_timeout(1200)
        await pls[0].wait_for_selector('.wmap', timeout=5000)
        ok('di 5' in await pls[0].inner_text('.topbar'), 'Che anno è?: 5 foto')
        ok(await pls[0].locator('[data-act=luck]').count() == 0, 'Che anno è?: niente tenta la fortuna')
        ok(await pls[0].locator('[data-act=rgsend]').is_disabled(), 'Che anno è?: senza segnaposto non si conferma')
        await shot(pls[0], 'n_time_guess.png')
        for i, pg in enumerate(pls):
            await pg.locator('#tyear').fill(str(1900 + 20 * i))
            await pg.tap('[data-act=tnudge][data-d="1"]')
            await pg.locator('.mapslot').scroll_into_view_if_needed(); await pg.wait_for_timeout(100)
            box = await pg.locator('.mapslot').bounding_box()
            await pg.mouse.click(box['x'] + box['width'] * (0.3 + 0.1 * i), box['y'] + box['height'] * 0.4)
            await pg.wait_for_timeout(150)
            await pg.tap('[data-act=rgsend]'); await pg.wait_for_timeout(150)
        await host.wait_for_timeout(600)
        await shot(pls[3], 'n_time_reveal.png')
        txt = await pls[3].inner_text('#app')
        ok('La foto è del' in txt and 'ha detto 1961' in txt, 'rivelazione di Che anno è? con stime')
        ok(await pls[3].locator('.wm-pin').count() >= 5, 'Che anno è?: segnaposto di tutti sulla mappa')
        g = await host.evaluate("H.S.game.results.map(r => [r.yp, r.lp, r.pts])")
        ok(all(0 <= y <= 5000 and 0 <= l <= 5000 and p == y + l for y, l, p in g), 'Che anno è?: punti anno + luogo fino a 10.000 ' + str(g))
        sc = await host.evaluate("[yearPts(0), yearPts(1), yearPts(2), yearPts(5), yearPts(7), yearPts(10), yearPts(20), yearPts(21), placePts(40), placePts(1e5), placePts(1e6), placePts(3e6), placePts(6e6), placePts(9e6)]")
        ok(sc == [5000, 4950, 4800, 3900, 3400, 2500, 1000, 0, 5000, 4500, 3500, 1500, 300, 12], 'Che anno è?: tabelle dei punti ' + str(sc))
        # a tempo scaduto si manda quello che c'è (anno sul cursore, segnaposto se c'è)
        await host.evaluate("const g=H.S.game; g.idx=1; g.guesses={}; g.results=null; g.phase='guess'; g.timer=3; g.deadline=Date.now()+3000; commit()")
        await pls[0].wait_for_timeout(400)
        await pls[0].tap('[data-act=tnudge][data-d="-1"]')
        await host.wait_for_timeout(5000)
        r0 = await host.evaluate("(H.S.game.results||[]).map(r => [r.guess.y, r.guess.lat, r.pts])")
        ok(len(r0) == 4 and any(y == 1949 and lat is None for y, lat, p in r0), 'Che anno è?: a tempo scaduto conta l\'anno anche senza segnaposto ' + str(r0))

        ws = [await overflow(x) for x in [host] + pls]
        ok(all(w <= 390 for w in ws), 'niente scroll orizzontale ' + str(ws))
        ok(not errs, 'errori JS: ' + str(errs))
        await b.close()

asyncio.run(main())
