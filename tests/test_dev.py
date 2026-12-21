# Modalità sviluppatore (password) e scorrimento automatico verso ruote e risultati.
# Serve il server locale: python3 -m http.server 8765 dalla cartella del progetto.
import asyncio
from playwright.async_api import async_playwright

fails = []
def ok(c, msg):
    print(('OK   ' if c else 'FAIL ') + msg)
    if not c: fails.append(msg)

INVIEW = """sel => { const e = document.querySelector(sel); if (!e) return false; const r = e.getBoundingClientRect();
  const tb = document.getElementById('tbar'); const top = tb && !tb.hidden ? tb.getBoundingClientRect().bottom : 0;
  return r.top >= top - 2 && r.bottom <= innerHeight + 2; }"""

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for name, vp in [('telefono', (390, 844)), ('pc', (1440, 900))]:
            ctx = await b.new_context(viewport={'width': vp[0], 'height': vp[1]}, has_touch=vp[0] < 700, is_mobile=vp[0] < 700)
            await ctx.route('**/*', lambda r: r.continue_() if 'localhost' in r.request.url else r.abort())
            pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.goto('http://localhost:8765/index.html'); await pg.wait_for_timeout(300)
            await pg.click('[data-act=devopen]'); await pg.wait_for_timeout(200)
            ok(await pg.locator('#idev').count() == 1, f'{name}: chiede la password')
            await pg.fill('#idev', 'sbagliata'); await pg.click('[data-act=devlogin]'); await pg.wait_for_timeout(200)
            ok(await pg.locator('.hint.err').count() == 1 and await pg.locator('.devcard').count() == 0, f'{name}: password sbagliata rifiutata')
            await pg.fill('#idev', 'admin'); await pg.press('#idev', 'Enter'); await pg.wait_for_timeout(500)
            ok(await pg.locator('.devcard').count() == 1, f'{name}: con admin entra nella modalità sviluppatore (scheda host)')
            n = await pg.locator('.devg').count()
            ok(n == await pg.evaluate('Object.keys(GAMES).length'), f'{name}: elenco di tutti i giochi, spareggio compreso ({n})')
            for g in ['coco', 'quiz', 'auction', 'geo', 'time', 'feud', 'bomb']:
                await pg.click(f'.devg[data-g={g}]'); await pg.wait_for_timeout(900)
                ok(await pg.locator('.gamepick').count() == 1, f'{name}: {g} scelto, compaiono impostazioni e Avvia')
                if g == 'quiz':
                    for k in range(3): await pg.locator('.qchip').nth(k * 5).click(); await pg.wait_for_timeout(100)
                    await pg.evaluate("window.scrollTo(0,0)"); await pg.evaluate("H.fkey=null; H.sel='coco'; commit(); H.sel='quiz'; commit()"); await pg.wait_for_timeout(900)
                # nel Tabellone l'elenco delle categorie è lungo: si mostra l'inizio (gioco scelto e categorie)
                ok(await pg.evaluate(INVIEW, '.gamepick' if g == 'quiz' else '[data-act="start"]'), f'{name}: {g} gioco scelto portato in vista')
                await pg.click('[data-act=start]'); await pg.wait_for_timeout(500)
                t = await pg.evaluate("H.S.game && H.S.game.type")
                ok(t == g, f'{name}: {g} parte direttamente ({t})')
                await pg.evaluate("window.scrollTo(0, 9999)")
                await pg.evaluate("H.S.game = null; commit()"); await pg.wait_for_timeout(300)
            # ruota dei giochi: scorro in fondo, giro, la ruota deve entrare in vista; quando si ferma, Avvia
            await pg.evaluate("H.sel = null; H.S.gspin = null; commit()"); await pg.wait_for_timeout(200)
            await pg.evaluate("window.scrollTo(0, 0)"); await pg.wait_for_timeout(100)
            await pg.evaluate("gameSpinStart()"); await pg.wait_for_timeout(900)
            ok(await pg.evaluate(INVIEW, '#gwheel'), f'{name}: ruota dei giochi portata in vista mentre gira')
            await pg.wait_for_timeout(3800)
            quiz = await pg.evaluate("H.sel") == 'quiz'
            ok(await pg.evaluate(INVIEW, '#gwheel + .wheel-label') and (quiz or await pg.evaluate(INVIEW, '[data-act="start"]')), f'{name}: a ruota ferma si vedono il gioco uscito e Avvia')
            # giocatore: ruota visibile anche sul suo telefono
            await pg.evaluate("H.sel = null; H.S.gspin = null; commit(); setTab('me')"); await pg.wait_for_timeout(200)
            await pg.evaluate("window.scrollTo(0, 9999)")
            await pg.evaluate("gameSpinStart()"); await pg.wait_for_timeout(900)
            ok(await pg.evaluate(INVIEW, '#gwheel'), f'{name}: giocatore vede la ruota senza scorrere')
            await pg.wait_for_timeout(3600)
            # inizio partita: il giocatore torna in cima
            await pg.evaluate("window.scrollTo(0, 9999); H.S.gspin=null; H.S.game=null; H.S.settings.geoTimer=0; GAMES.geo.start(H.S); commit()"); await pg.wait_for_timeout(700)
            ok(await pg.evaluate("scrollY") < 5, f'{name}: nuova schermata di gioco parte dall\'inizio')
            ov = await pg.evaluate("document.documentElement.scrollWidth > innerWidth + 1")
            ok(not ov, f'{name}: niente overflow')
            ok(not errs, f'{name}: nessun errore JS {errs}')
            await ctx.close()
        await b.close()
    print('\nTUTTO OK' if not fails else f'\n{len(fails)} problemi')

asyncio.run(main())
