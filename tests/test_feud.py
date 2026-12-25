"""Family Gay (sondaggio a squadre, richiesto dall'utente il 21 dicembre), in modalità prova con i bot.
Ruota delle squadre, sfida col pulsante, gioca o passa, 3 errori e furto, risposte decise dall'host,
risposte nascoste ai giocatori, punti di squadra e torneo, torneo a 2 squadre senza ruota.
Serve un server locale: python3 -m http.server 8765 dalla cartella del progetto."""
import asyncio, json, os, sys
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
        async def hg(a, extra=''):
            await pg.evaluate(f"GAMES.feud.hostAction(H.S, '{a}', {{{extra}}}); commit()"); await pg.wait_for_timeout(120)
        await pg.fill('#iname', 'Anna'); await pg.click('[data-act=prova]'); await pg.wait_for_timeout(400)
        await tab('host')
        ok(await state("tourGames().includes('feud')"), 'Family Gay è nei giochi del torneo (esce dalla ruota)')
        await pg.evaluate("H.sel='feud'; commit()"); await pg.wait_for_timeout(150)
        ok(await pg.locator('[data-chg=feudRounds]').count() == 1, 'impostazione: numero di round')
        await pg.select_option('[data-chg=feudRounds]', '3')
        ok(await state("H.S.settings.feudRounds") == 3, 'round scelti dall\'host')
        await pg.click('[data-act=start]'); await pg.wait_for_timeout(200)
        await pg.evaluate("H.S.game.rounds = 2")   # due round bastano per il test
        ok(await state("H.S.game.phase") == 'teams', 'tutti contro tutti: prima si fanno le squadre con la ruota')
        ok(await pg.locator('.scores').count() == 0, 'niente barra dei punti normale (ci sono le due squadre)')
        await pg.click('[data-act=hg][data-a=spin]'); await pg.wait_for_timeout(400)
        ok(await pg.locator('.wheelwrap').count() == 1, 'la ruota delle squadre gira')
        await shot('feud_wheel.png')
        ok(await until("H.S.game.teams.some(t => t.members.length)", 6000), 'il primo giocatore va in una squadra')
        await pg.click('[data-act=hg][data-a=skipdraw]'); await pg.wait_for_timeout(200)
        sizes = await state("H.S.game.teams.map(t => t.members.length)")
        ok(sorted(sizes) == [2, 2], f'squadre 2 contro 2: {sizes}')
        ok(await state("H.S.game.phase") == 'face', 'round 1: sfida')
        await pg.evaluate("window.botMove = () => null")
        g = await state("H.S.game"); A = await state("FEUD[H.S.game.q].a")
        # le risposte non arrivano ai giocatori
        vj = await state("JSON.stringify(H.S.order.map(id => viewFor(id)))")
        ok(not any(json.dumps(a[0])[1:-1] in vj for a in A), 'i giocatori non ricevono le risposte nascoste')
        ok(await pg.locator('button.fcell').count() == 0 and await pg.locator('.fcell.hid').count() == len(A), 'host: vede tutte le risposte; finché nessuno preme non si toccano')
        await shot('feud_host_face.png', True)
        me = await state("P.pid")
        f = g['face']['p']
        if me in f:
            await tab('me'); ok(await pg.is_visible('[data-act=fbuzz]'), 'sfidante: bottone PREMI'); await shot('feud_buzz.png')
            await pg.click('[data-act=fbuzz]'); await pg.wait_for_timeout(200); await tab('host')
            ok(await state("H.S.game.face.buzz") == me, 'ho premuto per primo')
        else:
            await pg.evaluate(f"GAMES.feud.onAction(H.S, '{f[0]}', {{type: 'buzz'}}); GAMES.feud.onAction(H.S, '{f[1]}', {{type: 'buzz'}}); commit()")
            ok(await state("H.S.game.face.buzz") == f[0], 'conta solo chi preme per primo')
        await pg.evaluate("GAMES.feud.onAction(H.S, 'nessuno', {type: 'buzz'})")
        first = await state("H.S.game.face.who"); t1 = await state(f"GAMES.feud.teamOf(H.S.game, '{first}')")
        ok(await pg.locator('button.fcell').count() == len(A), 'host: dopo il pulsante tocca la risposta detta')
        await hg('ans', 'i: 2')
        ok(await state("H.S.game.pot") == A[2][1] and await state("H.S.game.face.who") != first, 'risposta 3 trovata: ora risponde l\'altro sfidante')
        await hg('ans', 'i: 0')
        ok(await state("H.S.game.phase") == 'choose' and await state("H.S.game.won") == 1 - t1, 'l\'altro trova la risposta più data: vince la sfida')
        chooser = await state("H.S.game.chooser")
        await pg.evaluate("sendAct({type: 'choose', play: true})" if chooser != me else "0")
        if chooser != me: ok(await state("H.S.game.phase") == 'choose', 'chi non ha vinto la sfida non può scegliere')
        await pg.evaluate(f"GAMES.feud.onAction(H.S, '{chooser}', {{type: 'choose', play: false}}); commit()"); await pg.wait_for_timeout(100)
        ok(await state("H.S.game.phase") == 'play' and await state("H.S.game.ctrl") == t1, 'passa: gioca l\'altra squadra')
        cur1 = await state("H.S.game.cur")
        ok(await state(f"GAMES.feud.teamOf(H.S.game, '{cur1}')") == t1, 'risponde un membro della squadra che gioca')
        await tab('me'); await pg.wait_for_timeout(200); await shot('feud_player_play.png', True); await tab('host')
        await pg.evaluate("window.__x = 0; const f = SND.strike; SND.strike = () => { __x++; f(); }; 0")
        await hg('miss'); cur2 = await state("H.S.game.cur")
        ok(await state("__x") == 1, 'errore: suono della X (una volta, anche se host e giocatore sono sullo stesso telefono)')
        ok(await state("H.S.game.strikes") == 1 and cur2 != cur1, '1 errore, risponde il compagno dopo')
        await hg('ans', 'i: 1')
        await hg('miss'); await hg('miss')
        ok(await state("H.S.game.phase") == 'steal', '3 errori: l\'altra squadra può rubare')
        ok(await state("__x") == 3, 'una X per ogni errore')
        await shot('feud_host_steal.png', True)
        pot = await state("H.S.game.pot")
        await hg('ans', 'i: 3')
        sc = await state("H.S.game.score")
        ok(await state("H.S.game.phase") == 'result' and sc[1 - t1] == pot + A[3][1] and sc[t1] == 0, f'furto riuscito: {pot + A[3][1]} punti alla squadra che ruba')
        ok(await state(f"H.S.order.every(id => H.S.players[id].score === H.S.game.score[GAMES.feud.teamOf(H.S.game, id)])"), 'ogni giocatore ha i punti della sua squadra')
        ok(await state("viewFor(P.pid).board.every(c => c.t)"), 'a fine round si vedono tutte le risposte')
        await tab('me'); await pg.wait_for_timeout(200); await shot('feud_player_result.png', True); await tab('host')
        # round 2: gioca e trova tutto
        await hg('next')
        ok(await state("H.S.game.round") == 2 and await state("H.S.game.phase") == 'face', 'round 2')
        q2 = await state("H.S.game.q"); await hg('newq')
        ok(await state("H.S.game.q") != q2, 'l\'host può cambiare domanda prima che inizi')
        await hg('fbuzz', 't: 0')
        n = await state("FEUD[H.S.game.q].a.length")
        await hg('ans', 'i: 0')
        ok(await state("H.S.game.phase") == 'choose' and await state("H.S.game.won") == 0, 'risposta più data subito: sfida vinta')
        await hg('play')
        for i in range(1, n):
            await hg('ans', f'i: {i}')
        sc = await state("H.S.game.score")
        ok(await state("H.S.game.phase") == 'result' and await state("H.S.game.how") == 'all', 'trovate tutte: punti alla squadra che gioca')
        await hg('next')
        ok(await state("H.S.game.phase") == 'over', 'dopo i round scelti: fine')
        await pg.evaluate("commit()"); await pg.wait_for_timeout(200)
        row = await state("H.S.tour.log[H.S.tour.log.length - 1].row")
        win = 0 if sc[0] > sc[1] else 1
        wins = await state(f"H.S.game.teams[{win}].members")
        ok(all(r['pos'] == 1 for r in row if r['id'] in wins) and all(r['pos'] == 3 for r in row if r['id'] not in wins), 'torneo: i membri della squadra vincente sono primi a pari merito')
        await shot('feud_over.png', True)
        await pg.click('[data-act=tolobby]'); await pg.wait_for_timeout(200)

        # torneo a squadre con 2 squadre: niente ruota, si usano quelle
        await pg.evaluate("H.S.tour = freshTour(); H.S.mode = 'teams'; H.S.nTeams = 2; commit()")
        await pg.click('[data-act=drawstart]'); await pg.wait_for_timeout(300); await pg.click('[data-act=drawskip]'); await pg.wait_for_timeout(200)
        await pg.evaluate("H.sel='feud'; commit()"); await pg.click('[data-act=start]'); await pg.wait_for_timeout(200)
        ok(await state("H.S.game.phase") == 'face' and await state("H.S.game.fixed"), 'torneo a 2 squadre: niente ruota, si parte subito')
        ok(await state("JSON.stringify(H.S.game.teams.map(t => t.members)) === JSON.stringify(H.S.teams.map(t => t.members))"), 'stesse squadre del torneo')
        await hg('fbuzz', 't: 1'); await hg('ans', 'i: 0'); await hg('play')
        n = await state("FEUD[H.S.game.q].a.length")
        for i in range(1, n): await hg('ans', f'i: {i}')
        await pg.evaluate("H.S.game.round = H.S.game.rounds"); await hg('next'); await pg.evaluate("commit()")
        row = await state("H.S.tour.log[H.S.tour.log.length - 1].row")
        ok(row[0]['pos'] != row[1]['pos'] and [r for r in row if r['pos'] == 1][0]['id'] == 'T1', 'torneo a squadre: vince la squadra giusta (media dei membri)')
        ok(not errs, 'nessun errore JS: ' + '; '.join(errs))
        print('FALLITI:', fails or 'nessuno')
        await b.close()
        if fails: sys.exit(1)

asyncio.run(main())
