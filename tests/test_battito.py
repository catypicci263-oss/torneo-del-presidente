"""Telefono congelato (pagina bloccata per mezzo minuto): l'host lo segna scollegato, al risveglio si ricollega da solo e aggiornato.
Usa il server PeerJS vero (serve internet) e il server locale sulla porta 8765."""
import asyncio, sys, time
from playwright.async_api import async_playwright
U = 'http://localhost:8765/index.html'
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(); errs = []; fails = []
        def ok(c, m): print(('OK   ' if c else 'FAIL ') + m, flush=True); (None if c else fails.append(m))
        async def phone():
            c = await b.new_context(viewport={'width': 390, 'height': 664}); g = await c.new_page(); g.on('pageerror', lambda e: errs.append(str(e))); await g.goto(U); return g
        async def until(g, js, t):
            s = time.time()
            while time.time() - s < t:
                if await g.evaluate(js): return True
                await g.wait_for_timeout(150)
            return False
        h, a, u = await asyncio.gather(phone(), phone(), phone())
        await h.click('[data-act=host]'); ok(await until(h, "H && H.peer && H.peer.open", 25), 'stanza creata'); code = await h.evaluate("H.code")
        for g, n in ((a, 'Anna'), (u, 'Ugo')): await g.goto(U + '?r=' + code); await g.fill('#iname', n); await g.click('[data-act=join]'); ok(await until(g, "!!(P && P.view)", 30), n + ' entra')
        await h.evaluate("H.sel = 'auction'; H.S.settings.auctionTimer = 0; commit(); ACT.start()"); await until(a, "P.view.screen === 'auction'", 8)
        busy = "ms => { const e = Date.now() + ms; while (Date.now() < e); }"
        f = asyncio.ensure_future(a.evaluate(busy, 31000)); await h.wait_for_timeout(30000)
        ok(await h.evaluate("activeIds(H.S).length === 1"), 'telefono di Anna congelato: dopo 25 s l\'host la segna scollegata'); await h.evaluate("H.S.players[H.S.order[0]].score = 5; commit()"); await f
        ok(await until(a, "P.connected && P.view.players[0].score === 5", 15) and await h.evaluate("activeIds(H.S).length === 2 && H.S.order.length === 2"), 'al risveglio torna da sola, aggiornata e senza doppioni')
        f = asyncio.ensure_future(h.evaluate(busy, 12000)); await u.wait_for_timeout(10500); ok(await u.evaluate("!P.connected && /riprovo/.test(P.status)"), 'telefono dell\'host congelato: i giocatori vedono che si sta riprovando'); await f
        ok(await until(a, "P.connected", 25) and await until(u, "P.connected", 25) and await h.evaluate("H.S.order.length === 2 && H.S.game.type === 'auction'"), 'l\'host si riprende: tornano tutti nella stessa partita')
        ok(await h.evaluate("(() => { const S = H.S, id = S.order[1]; S.draw = { kind: 'order', queue: S.order.slice(), done: [id], spin: null, active: true, rot: 0 }; kick(id); drawFinish(); return S.order.length === 1 && S.order.every(x => S.players[x]); })()"), 'espulso mentre gira la ruota: non resta un fantasma')
        ok(not errs, 'nessun errore JS ' + str(errs[:2])); await b.close(); print('FALLITI:', len(fails)); sys.exit(1 if fails else 0)
asyncio.run(main())
