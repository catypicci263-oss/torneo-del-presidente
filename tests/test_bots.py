"""Simulazione della modalità prova: un solo telefono fa host e giocatore, contro i bot.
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
            else: await r.abort()   # niente PeerJS: la modalità prova non usa la rete
        await ctx.route('**/*', route)
        errs = []
        pg = await ctx.new_page()
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('dialog', lambda d: asyncio.ensure_future(d.accept()))
        await pg.goto(URL)
        fails = []
        def ok(cond, msg):
            print(('OK   ' if cond else 'FAIL ') + msg)
            if not cond: fails.append(msg)
        shot = lambda n, full=True: pg.screenshot(path=os.path.join(SHOTS, n), full_page=full)
        state = lambda js: pg.evaluate(js)
        async def tab(t): await pg.tap(f'#tbar [data-tab={t}]'); await pg.wait_for_timeout(150)
        async def tolobby():
            await pg.tap('[data-act=tolobby]')
            if await pg.locator('.modal').count(): await pg.tap('.modal [data-m=y]')
            await pg.wait_for_timeout(100)
        async def until(js, ms=20000):
            for _ in range(ms // 200):
                if await state(js): return True
                await pg.wait_for_timeout(200)
            return False

        await pg.fill('#iname', 'Anna'); await pg.tap('[data-act=prova]'); await pg.wait_for_timeout(300)
        ok(await pg.is_visible('#tbar'), 'barra della modalità prova visibile')
        ok('sei dentro' in await pg.inner_text('#app'), 'la mia vista da giocatore è in lobby')
        await shot('b_me_lobby.png')
        await tab('host')
        ok(await pg.locator('.plist li').count() == 4, '4 giocatori: io + 3 bot')
        await pg.tap('[data-act=addbot]'); await pg.wait_for_timeout(100)
        ok(await pg.locator('.bottag').count() == 4, 'aggiunto un bot (4 bot)')
        await pg.tap('[data-act=rmbot]'); await pg.wait_for_timeout(100)
        ok(await pg.locator('.bottag').count() == 3, 'tolto un bot (3 bot)')
        await shot('b_host_lobby.png')

        # --- ruota a squadre con i bot ---
        await pg.tap('[data-act=setmode][data-m=teams]'); await pg.tap('[data-act=drawstart]'); await pg.wait_for_timeout(300)
        await pg.tap('[data-act=drawskip]'); await pg.wait_for_timeout(200)
        ok(await state('H.S.teams.map(t => t.members.length).join()') == '2,2', 'squadre 2+2 con i bot')
        await pg.tap('[data-act=setmode][data-m=ffa]'); await pg.wait_for_timeout(100)

        # --- Coco Rido: il giudice è sempre l'host; giocano tutti ---
        await pg.tap('[data-act=gspin]')
        ok(await until("H.sel !== null", 8000), 'la ruota dei giochi sceglie: ' + str(await state('H.sel')))
        await shot('b_gwheel.png')
        await pg.evaluate("H.sel='coco'; commit()")
        await pg.tap('[data-act=start]'); await tab('me')
        for rnd in range(2):
            await pg.wait_for_timeout(200)
            await pg.tap('[data-act=pcard][data-i="0"]')
            if not await pg.is_visible('[data-act=psubmit]'): await pg.tap('[data-act=pcard][data-i="1"]')
            await pg.tap('[data-act=psubmit]')
            ok(await until("H.S.game.phase === 'judge'"), 'Coco: i bot giocano le carte da soli, si passa all\'host')
            await pg.wait_for_timeout(1500)
            ok(await state("H.S.game.phase") == 'judge', 'Coco: i bot non scelgono la vincente')
            ok(await pg.is_visible('#tbar [data-tab=host] .dot'), 'pallino sul telefono host: tocca all\'host giudicare')
            await tab('host')
            ok(await pg.locator('[data-act=hg][data-a=pick]').count() == 4, 'Coco: l\'host vede le 4 risposte con il bottone Vince')
            await pg.tap('[data-act=hg][data-a=pick] >> nth=0'); await pg.wait_for_timeout(200)
            ok(await state("H.S.game.phase") in ('result', 'over'), 'Coco: l\'host ha scelto la vincitrice')
            if rnd == 0: await pg.tap('[data-act=hg][data-a=next]')
            await tab('me')
        await shot('b_coco_result.png')

        # --- Il Tabellone ---
        await tab('host'); await tolobby(); await pg.evaluate("H.sel='quiz'; H.S.settings.quizSel=['Storia','Videogiochi','Sanremo','Domande trabocchetto','Rap: crew e gruppi','Calcio']; commit()"); await pg.tap('[data-act=start]')
        await tab('me')
        await pg.wait_for_timeout(200)
        for k in range(3):
            mine = await state("H.S.game.picker === P.pid")
            ok(await pg.locator('.board button.cell').count() == 0, 'Tabellone: sul mio telefono il tabellone è bloccato')
            await pg.wait_for_timeout(1500)
            ok(await state("H.S.game.phase") == 'pick', 'Tabellone: i bot non scelgono la casella da soli')
            await tab('host'); await pg.locator('.board button.cell').first.tap(); await tab('me')
            if mine: ok('Tocca a te' in await pg.inner_text('#app'), 'Tabellone: al mio turno rispondo io')
            else: ok(await state("H.S.game.phase") == 'q', 'Tabellone: l\'host sceglie la casella per il bot di turno')
            await pg.wait_for_timeout(200)
            ans = await state('Quiz.q(H.S.game).ans')
            mine = await pg.evaluate("(() => { const c = document.getElementById('app').cloneNode(true); c.querySelectorAll('.scores,.plist,.board').forEach(e => e.remove()); document.body.appendChild(c); const s = c.innerText; c.remove(); return s; })()")
            ok(ans not in mine or ans in await state('Quiz.q(H.S.game).q'), 'Tabellone: sul mio telefono la risposta non c\'è (risposta: %s)' % ans)
            ok(await state("!JSON.stringify(P.view).includes(JSON.stringify(Quiz.q(H.S.game).ans))"), 'Tabellone: la risposta non è nemmeno nei dati del mio telefono')
            if k == 0: await shot('b_quiz_q.png')
            await tab('host')
            ok(ans in await pg.inner_text('#app'), "Tabellone: l'host vede la risposta")
            await pg.tap('[data-act=hg][data-a=%s]' % ('wrong' if k == 1 else 'right')); await pg.wait_for_timeout(200)
            ok(await state("H.S.game.phase") == 'rev', "Tabellone: l'host giudica")
            if k == 0: await shot('b_quiz_rev.png')
            await pg.tap('[data-act=hg][data-a=next]'); await pg.wait_for_timeout(100)
            await tab('me')
        await tab('host')

        # --- Che anno è? ---
        await tolobby(); await pg.evaluate("H.sel='time'; commit()"); await pg.tap('[data-act=start]')
        await tab('me')
        ok(await until("H.S.game.phase === 'guess'"), 'Che anno è?: foto caricate')
        await pg.wait_for_timeout(300)
        await pg.locator('.mapslot').scroll_into_view_if_needed(); await pg.wait_for_timeout(100)
        box = await pg.locator('.mapslot').bounding_box()
        await pg.mouse.click(box['x'] + box['width'] * 0.5, box['y'] + box['height'] * 0.4); await pg.wait_for_timeout(150)
        await pg.tap('[data-act=rgsend]')
        ok(await until("H.S.game.phase === 'reveal'"), 'Che anno è?: i bot stimano anno e luogo')
        ok(await state("H.S.game.results.every(r => r.guess.lat != null && r.pts === r.yp + r.lp)"), 'Che anno è?: tutti con segnaposto, punti anno + luogo')
        await shot('b_time_reveal.png')

        # --- Asta ---
        await tab('host'); await tolobby(); await pg.evaluate("H.sel='auction'; commit()"); await pg.tap('[data-act=start]')
        await tab('me')
        ok(await until("H.S.game.phase === 'guess'"), 'Asta: opere caricate')
        await pg.fill('#aguess', '50'); await pg.tap('[data-act=aguess]')
        ok(await until("H.S.game.phase === 'reveal'"), 'Asta: i bot fanno l\'offerta')

        # --- Dove siamo?: rispondono solo i bot, poi l'host rivela ---
        await tab('host'); await tolobby(); await pg.evaluate("H.sel='geo'; commit()"); await pg.tap('[data-act=start]')
        ok(await until("H.S.game.phase === 'guess'"), 'Dove siamo?: foto caricate')
        ok(await until("Object.keys(H.S.game.guesses).length === 3"), 'Dove siamo?: i 3 bot mettono il segnaposto')
        await pg.tap('[data-act=hg][data-a=reveal]'); await pg.wait_for_timeout(300)
        ok(await state("H.S.game.results.every(r => r.note !== undefined)") and await state("H.S.game.phase") == 'reveal', 'Dove siamo?: rivelazione con le distanze dei bot')
        await shot('b_geo_host.png')
        ok(await pg.evaluate('document.documentElement.scrollWidth') <= 390, 'niente overflow orizzontale')
        await tolobby(); await pg.tap('[data-act=closeroom]'); await pg.tap('.modal [data-m=y]'); await pg.wait_for_timeout(200)
        ok(await pg.is_hidden('#tbar') and await pg.is_visible('[data-act=prova]'), 'chiusa la prova, torno alla home')
        ok(not errs, 'nessun errore JS ' + str(errs))
        await b.close()
        sys.exit(1 if fails else 0)

asyncio.run(main())
