# Adattamento al dispositivo: telefono (una colonna), iPad verticale (lobby su due colonne),
# iPad orizzontale e PC (nei giochi immagine a sinistra e comandi a destra). Niente overflow orizzontale.
# Serve il server locale: python3 -m http.server 8765 dalla cartella del progetto.
import asyncio
from playwright.async_api import async_playwright

DEV = {'telefono': (390, 844, True), 'ipad verticale': (820, 1180, True), 'ipad orizzontale': (1180, 820, True), 'pc': (1440, 900, False)}
fails = []
def ok(c, msg):
    print(('OK   ' if c else 'FAIL ') + msg)
    if not c: fails.append(msg)

async def side_by_side(pg, a, b):
    ra = await pg.locator(a).first.bounding_box(); rb = await pg.locator(b).first.bounding_box()
    return bool(ra and rb and ra['width'] > 0 and ra['x'] + ra['width'] <= rb['x'] + 1)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for name, (w, h, touch) in DEV.items():
            ctx = await b.new_context(viewport={'width': w, 'height': h}, has_touch=touch, is_mobile=touch and w < 700)
            await ctx.route('**/*', lambda r: r.continue_() if 'localhost' in r.request.url else r.abort())
            pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.goto('http://localhost:8765/index.html'); await pg.wait_for_timeout(300)
            wide, tab = w >= 1024, w >= 720
            ok(await side_by_side(pg, '.split.home>.sa', '.split.home>.sb') == tab, f'{name}: home {"su due colonne" if tab else "in colonna"}')
            await pg.goto('http://localhost:8765/index.html?prova'); await pg.wait_for_timeout(600)
            await pg.evaluate("setTab('host')"); await pg.wait_for_timeout(300)
            ok(await side_by_side(pg, '.split.lobby>.sa', '.split.lobby>.sb') == tab, f'{name}: lobby host {"su due colonne" if tab else "in colonna"}')
            for g, stage in [('geo', '.photo'), ('time', '.photo'), ('auction', '.artstage'), ('quiz', None), ('coco', '.bcard')]:
                js = "H.S.game=null; H.S.settings.geoTimer=0; H.S.settings.timeTimer=0; GAMES.%s.start(H.S);" % g
                if g == 'quiz': js += "H.S.game.picker=P.pid; GAMES.quiz.onAction(H.S,P.pid,{type:'pick',c:0,v:1});"
                await pg.evaluate(js + "commit(); setTab('me')"); await pg.wait_for_timeout(900)
                st = stage or '.qcard'
                sbs = await side_by_side(pg, '.split.duo>.sa', '.split.duo>.sb') if await pg.locator('.split.duo').count() else False
                ok(sbs == wide, f'{name}: {g} {"immagine e comandi affiancati" if wide else "in colonna"}')
                ok(await pg.locator(st).first.is_visible(), f'{name}: {g} si vede {st}')
                ov = await pg.evaluate("document.documentElement.scrollWidth > innerWidth + 1")
                ok(not ov, f'{name}: {g} niente overflow orizzontale')
                if g in ('geo', 'time') and wide:
                    bt = await pg.locator('[data-act=rgsend]').bounding_box()
                    ok(bt and bt['y'] + bt['height'] <= h, f'{name}: bottone sotto la mappa visibile senza scorrere')
            ok(not errs, f'{name}: nessun errore JS {errs}')
            await ctx.close()
        await b.close()
    print('\nTUTTO OK' if not fails else f'\n{len(fails)} problemi')

asyncio.run(main())
