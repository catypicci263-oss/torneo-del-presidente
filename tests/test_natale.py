"""Tema di Natale: acceso di base, cappellino sull'ultima E, neve che non blocca i tocchi, si spegne dalla home e dal menu,
la scelta resta sul telefono, spento torna il viola di sempre. Serve il server locale sulla porta 8765."""
import asyncio, os, sys
from playwright.async_api import async_playwright
SHOTS = os.environ.get('SHOTS')
URL = 'http://localhost:8765/index.html'
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(); fails = []; errs = []
        def ok(c, m):
            print(('OK   ' if c else 'FAIL ') + m)
            if not c: fails.append(m)
        ctx = await b.new_context(viewport={'width': 360, 'height': 640}, has_touch=True, is_mobile=True, device_scale_factor=2)
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        async def shot(n):
            if SHOTS: await pg.screenshot(path=os.path.join(SHOTS, n + '.png'))
        await pg.goto(URL); await pg.wait_for_timeout(400)
        ok(await pg.evaluate("document.documentElement.classList.contains('xmas') && getComputedStyle(document.body).backgroundColor === 'rgb(20, 96, 62)'"), 'tema acceso di base, sfondo verde')
        ok(await pg.evaluate("document.querySelector('meta[name=theme-color]').content") == '#14603e', 'barra del telefono dello stesso colore')
        ok((await pg.inner_text('.brand')).upper().split() == ['IL', 'TORNEO', 'DEL', 'PRESIDENTE'], 'il titolo si legge ancora intero')
        r = await pg.evaluate("(() => { const e = document.querySelector('.hatE').getBoundingClientRect(), h = document.querySelector('.hatE svg').getBoundingClientRect(); return { cx: Math.abs((h.left + h.right) / 2 - (e.left + e.right) / 2), w: e.width, up: h.top < e.top + e.height * .2, right: h.right <= innerWidth }; })()")
        ok(r['cx'] < r['w'] * .6 and r['up'] and r['right'], 'cappellino sopra l\'ultima E: ' + str(r))
        n = await pg.evaluate("document.querySelectorAll('.snow.back i').length"); ok(n >= 20, f'nevica ({n} fiocchi dietro)')
        y = "[...document.querySelectorAll('.snow i')].map(e => e.getBoundingClientRect().top)"
        a = await pg.evaluate(y); await pg.wait_for_timeout(500); c = await pg.evaluate(y)
        ok(sum(1 for i, j in zip(a, c) if j > i) > len(a) * .8, 'i fiocchi scendono')
        ok(await pg.evaluate("[...document.querySelectorAll('.snow')].every(e => getComputedStyle(e).pointerEvents === 'none')"), 'la neve non blocca i tocchi')
        ok(await pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), 'home: nessun overflow a 360 px')
        # spento dalla home, resta spento
        await pg.click('.xmasbtn'); await pg.wait_for_timeout(200)
        off = "!document.documentElement.classList.contains('xmas') && !document.querySelector('.snow') && getComputedStyle(document.body).backgroundColor === 'rgb(91, 63, 228)' && getComputedStyle(document.querySelector('.hatE svg')).display === 'none'"
        ok(await pg.evaluate(off), 'spento dalla home: viola di sempre, niente neve né cappellino')
        await pg.reload(); await pg.wait_for_timeout(300); ok(await pg.evaluate(off), 'resta spento dopo aver ricaricato')
        await pg.click('.xmasbtn'); await pg.wait_for_timeout(200); ok(not await pg.evaluate(off), 'si riaccende')
        # in partita
        await pg.fill('#iname', 'Anna'); await pg.click('[data-act=prova]'); await pg.wait_for_timeout(500); await pg.evaluate("window.botMove = () => null; 0")
        ok(await pg.evaluate("getComputedStyle(document.querySelector('.snow.front')).display !== 'none'"), 'in lobby qualche fiocco passa anche davanti')
        await pg.click('[data-act=fab]'); await pg.wait_for_timeout(300)
        ok(await pg.evaluate("(() => { const t = document.querySelector('#fab .tray').getBoundingClientRect(); return t.left >= 0 && t.right <= innerWidth; })()"), 'il menu delle reazioni sta tutto nello schermo')
        await pg.click('#fab [data-act=xmas]'); await pg.wait_for_timeout(200); ok(await pg.evaluate("!XMAS && !document.querySelector('.snow')"), 'si spegne anche dal menu')
        await pg.click('#fab [data-act=xmas]'); await pg.wait_for_timeout(200); ok(await pg.evaluate("XMAS && !!document.querySelector('.snow')"), 'e si riaccende')
        await pg.click('[data-act=fab]')
        await pg.evaluate("H.sel = 'auction'; commit(); ACT.start()"); await pg.wait_for_timeout(1200)
        ok(await pg.evaluate("getComputedStyle(document.querySelector('.snow.front')).display === 'none' && getComputedStyle(document.querySelector('.snow.back')).display !== 'none'"), 'durante il gioco la neve resta solo dietro')
        for k in ('auction', 'time', 'geo', 'quiz', 'coco', 'feud'):
            await pg.evaluate("k => { const S = H.S; S.game = null; S.gspin = null; H.sel = k; if (k === 'quiz') S.settings.quizSel = QUIZ.slice(0, 4).map(c => c.cat); S.settings.geoMode = 'photo'; commit(); ACT.start(); }", k)
            await pg.wait_for_timeout(700)
            for t in ('host', 'me'):
                await pg.click(f'#tbar [data-tab={t}]'); await pg.wait_for_timeout(250); await shot(f'x_{k}_{t}')
                ok(await pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), f'{k} ({t}): nessun overflow')
        await pg.click('#tbar [data-tab=host]')
        await pg.evaluate("(() => { const S = H.S; S.game = null; H.sel = 'auction'; S.settings.auctionRounds = 5; commit(); ACT.start(); })()"); await pg.wait_for_timeout(500)
        await pg.evaluate("(() => { const g = H.S.game; H.S.order.forEach((id, i) => H.S.players[id].score = 9 - i * 2); g.idx = g.items.length - 1; g.phase = 'over'; commit(); })()"); await pg.wait_for_timeout(500); await shot('x_over_host')
        await pg.click('#tbar [data-tab=me]'); await pg.wait_for_timeout(500); await shot('x_over_me')
        # movimento ridotto
        c2 = await b.new_context(viewport={'width': 390, 'height': 844}, reduced_motion='reduce'); p2 = await c2.new_page(); await p2.goto(URL); await p2.wait_for_timeout(200)
        ok(await p2.evaluate("document.documentElement.classList.contains('xmas') && !document.querySelector('.snow')"), 'con movimento ridotto: tema sì, neve no')
        ok(not errs, 'nessun errore JS ' + str(errs[:3]))
        await b.close(); print('FALLITI:', len(fails)); sys.exit(1 if fails else 0)
asyncio.run(main())
