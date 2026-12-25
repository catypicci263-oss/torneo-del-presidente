"""Tocchi e scorrimento con dita vere (eventi touch del browser): segnaposto nei due giochi con la mappa, dito lento o tremante,
pagina ridisegnata col dito giù, pizzico, mappa che lascia scorrere la pagina, barra dell'anno, nessun bottone coperto, su più misure di telefono.
Serve il server locale sulla porta 8765."""
import asyncio, sys
from playwright.async_api import async_playwright
URL = 'http://localhost:8765/index.html'
AUDIT = """() => { const out = [], hid = e => e.matches('details:not([open]) *') && !e.matches('summary, summary *');
  document.querySelectorAll('details').forEach(d => d.open = true);
  for (const e of document.querySelectorAll('button, input, select, summary, [data-act]')) {
    const cs = getComputedStyle(e); if (e.disabled || e.closest('#fab, .hapt, .yr') || cs.visibility === 'hidden' || hid(e)) continue;
    e.scrollIntoView({ block: 'center', behavior: 'instant' }); const r = e.getBoundingClientRect(); if (!r.width || !r.height) continue;
    const n = (e.dataset.act || e.id || e.className || e.tagName) + ' ' + (e.textContent || '').trim().slice(0, 16);
    const bad = [[.5, .5], [.12, .2], [.88, .2], [.12, .8], [.88, .8]].filter(([a, b]) => { const t = document.elementFromPoint(r.left + r.width * a, r.top + r.height * b); return !(t && (t === e || e.contains(t))); });
    if (bad.length) out.push(n + ' coperto'); if (r.height < 36 || r.width < 34) out.push(n + ' troppo piccolo'); }
  return [...new Set(out)]; }"""
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(); fails = []; errs = []
        def ok(c, m):
            print(('OK   ' if c else 'FAIL ') + m, flush=True)
            if not c: fails.append(m)
        async def phone(w, h):
            c = await b.new_context(viewport={'width': w, 'height': h}, has_touch=True, is_mobile=True); pg = await c.new_page()
            pg.on('pageerror', lambda e: errs.append(str(e))); await pg.goto(URL); pg.cdp = await c.new_cdp_session(pg)
            await pg.fill('#iname', 'Anna'); await pg.click('[data-act=prova]'); await pg.wait_for_timeout(200); await pg.evaluate("window.botMove = () => null; 0"); return pg
        async def touch(pg, t, pts): await pg.cdp.send('Input.dispatchTouchEvent', {'type': t, 'touchPoints': [{'x': x, 'y': y, 'id': i} for i, (x, y) in enumerate(pts)]})
        async def tap(pg, x, y, hold=40, jit=0):
            await touch(pg, 'touchStart', [(x, y)]); await asyncio.sleep(hold / 1000)
            if jit: await touch(pg, 'touchMove', [(x + jit, y)])
            await touch(pg, 'touchEnd', []); await asyncio.sleep(.13)
        async def drag(pg, a, z, n=14):
            await touch(pg, 'touchStart', [a])
            for i in range(1, n + 1): await touch(pg, 'touchMove', [(a[0] + (z[0] - a[0]) * i / n, a[1] + (z[1] - a[1]) * i / n)]); await asyncio.sleep(.016)
            await touch(pg, 'touchEnd', []); await asyncio.sleep(.2)
        async def game(pg, k, tab='me'):
            await pg.evaluate("k => { const S = H.S; S.game = null; S.gspin = null; H.sel = k; if (k === 'quiz') S.settings.quizSel = QUIZ.slice(0, 4).map(c => c.cat); Object.assign(S.settings, { geoMode: 'photo', geoTimer: 0, timeTimer: 0, auctionTimer: 0 }); commit(); ACT.start(); }", k)
            for _ in range(30):
                if await pg.evaluate("H.S.game && H.S.game.phase !== 'loading'"): break
                await pg.wait_for_timeout(50)
            await pg.click(f'#tbar [data-tab={tab}]'); await pg.wait_for_timeout(420)
        async def center(pg, sel):
            await pg.evaluate("s => document.querySelector(s).scrollIntoView({ block: 'center', behavior: 'instant' })", sel); await pg.wait_for_timeout(120); return await pg.locator(sel).bounding_box()
        for w, h in ((360, 640), (390, 664)):
            pg = await phone(w, h)
            for k in ('geo', 'time'):
                await game(pg, k); q = await center(pg, '.mapslot'); T = f'{k} {w}px: '
                miss = 0; tot = 0
                for fy in (.08, .3, .5, .7, .92):
                    for fx in (.06, .3, .5, .7):
                        x, y = q['x'] + q['width'] * fx, q['y'] + q['height'] * fy
                        if await pg.evaluate("([x, y]) => !document.elementFromPoint(x, y).closest('.wm-touch')", [x, y]): continue
                        tot += 1; await pg.evaluate("P.pin = null; 0"); await tap(pg, x, y, 10)
                        d = await pg.evaluate("([x, y]) => { if (!P.pin) return 999; const r = MAP.el.getBoundingClientRect(), s = wmScreen(P.pin.lat, P.pin.lng); return Math.hypot(s[0] - (x - r.left), s[1] - (y - r.top)); }", [x, y]); miss += d > 3
                ok(tot >= 15 and miss == 0, T + f'segnaposto giusto in {tot - miss} punti su {tot}')
                x, y = q['x'] + q['width'] * .4, q['y'] + q['height'] * .45
                async def pinned(**o): await pg.evaluate("P.pin = null; 0"); await tap(pg, x, y, **o); return await pg.evaluate("!!P.pin")
                ok(await pinned(hold=900), T + 'tocco lento'); ok(await pinned(jit=9), T + 'dito che trema')
                await touch(pg, 'touchStart', [(x, y)]); await pg.evaluate("TOUCH.on = false; TOUCH.until = 0; P.rkey = null; renderPlayer(); 0"); await touch(pg, 'touchEnd', []); await pg.wait_for_timeout(150)
                ok(await pinned() and await pinned(), T + 'dopo un ridisegno col dito sulla mappa')
                k0 = await pg.evaluate("MAP.k"); await touch(pg, 'touchStart', [(x - 25, y), (x + 25, y)])
                for i in range(1, 9): await touch(pg, 'touchMove', [(x - 25 - i * 6, y), (x + 25 + i * 6, y)]); await asyncio.sleep(.016)
                await touch(pg, 'touchEnd', []); await pg.wait_for_timeout(250)
                ok(await pg.evaluate("MAP.k") > k0 * 1.8 and await pinned(), T + 'pizzico per ingrandire, poi il segnaposto si mette ancora')
                a = await pg.evaluate("[MAP.tx, scrollY]"); await drag(pg, (x, y), (x - 80, y + 4)); c = await pg.evaluate("[MAP.tx, scrollY]")
                ok(c[0] < a[0] - 40 and c[1] == a[1], T + 'trascinando di lato si muove la mappa, non la pagina')
                await pg.evaluate("wmHome(); scrollTo(0, 9999)"); await pg.wait_for_timeout(200); q2 = await pg.locator('.mapslot').bounding_box(); s0 = await pg.evaluate("scrollY")
                cx = q2['x'] + 120; cy = q2['y'] + 40; await drag(pg, (cx, cy), (cx, cy + 200), 20)
                ok(await pg.evaluate("scrollY") < s0 - 60, T + 'dalla mappa si riesce a scorrere la pagina')
                b0 = await pg.evaluate("(() => { const f = document.querySelector('#fab .fabbtn').getBoundingClientRect(), s = document.querySelector('.btn.sticky').getBoundingClientRect(); return f.left >= s.right && f.right <= innerWidth; })()")
                ok(b0, T + 'faccina accanto al bottone, senza coprirlo')
            # barra dell'anno (il gioco è ancora Che anno è?)
            q = await center(pg, '.yr'); y = q['y'] + q['height'] / 2; val = "+document.getElementById('tyear').value"
            await tap(pg, q['x'] + q['width'] * .85, y); v1 = await pg.evaluate(val); await tap(pg, q['x'] + q['width'] * .2, q['y'] + 5); v2 = await pg.evaluate(val)
            ok(1985 < v1 < 2010 and 1840 < v2 < 1870 and await pg.evaluate("+P.draft") == v2, f'{w}px: barra dell\'anno, si tocca ovunque ({v1}, {v2})')
            await drag(pg, (q['x'] + 80, y), (q['x'] + 200, y)); v3 = await pg.evaluate(val); ok(v3 > v2 + 40, f'{w}px: barra dell\'anno, si trascina ({v3})')
            await pg.evaluate("scrollBy(0, -60)"); q = await pg.locator('.yr').bounding_box(); s0 = await pg.evaluate("scrollY"); await drag(pg, (q['x'] + 150, q['y'] + 20), (q['x'] + 152, q['y'] - 130))
            ok(await pg.evaluate("scrollY") > s0 + 40 and await pg.evaluate(val) == v3, f'{w}px: scorrendo in verticale sopra la barra l\'anno non cambia')
            await pg.context.close()
        # ridisegno rimandato mentre il dito è giù
        pg = await phone(360, 640); await pg.click('#tbar [data-tab=host]'); q = await center(pg, '[data-act=setmode][data-m=teams]')
        await pg.evaluate("window.__b = document.querySelector('[data-act=setmode][data-m=teams]'); 0")
        await touch(pg, 'touchStart', [(q['x'] + 40, q['y'] + 20)]); await pg.evaluate("commit(); 0")
        ok(await pg.evaluate("__b.isConnected"), 'col dito su un bottone la pagina aspetta a ridisegnarsi')
        await touch(pg, 'touchEnd', []); await pg.wait_for_timeout(300); ok(await pg.evaluate("H.S.mode === 'teams' && !__b.isConnected"), 'poi il tocco conta e la pagina si aggiorna')
        await touch(pg, 'touchStart', [(20, 300)]); await pg.evaluate("window.__c = $app.firstElementChild; commit(); 0"); await pg.wait_for_timeout(1500); ok(await pg.evaluate("!__c.isConnected"), 'dito fermo a lungo: la pagina si aggiorna lo stesso'); await touch(pg, 'touchEnd', [])
        ok(await pg.evaluate("getComputedStyle(document.documentElement).overscrollBehaviorY === 'none' && getComputedStyle(document.body).overflowY === 'visible'"), 'scorre solo la pagina e tirando giù non si ricarica')
        await pg.context.close()
        # nessun bottone coperto o troppo piccolo
        async def audit(w, h):
            pg = await phone(w, h); bad = []
            for k in ('auction', 'time', 'geo', 'quiz', 'coco', 'feud', 'bomb'):
                for tab in ('me', 'host'): await game(pg, k, tab); bad += [f'{k}/{tab}: {x}' for x in await pg.evaluate(AUDIT)]
            await pg.evaluate("H.S.game = null; commit(); 0"); bad += ['lobby: ' + x for x in await pg.evaluate(AUDIT)]
            bad += [] if await pg.evaluate("document.documentElement.scrollWidth <= innerWidth") else ['overflow']; await pg.context.close(); return w, h, bad
        for w, h, bad in await asyncio.gather(audit(320, 568), audit(390, 664), audit(412, 915), audit(844, 390)): ok(not bad, f'{w}×{h}: tutti i bottoni si toccano ' + '; '.join(bad[:4]))
        ok(not errs, 'nessun errore JS ' + str(errs[:3])); await b.close(); print('FALLITI:', len(fails)); sys.exit(1 if fails else 0)
asyncio.run(main())
