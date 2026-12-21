"""Personaggi (avatar): scelta in home e in lobby, bloccata durante le partite. Stanza vera simulata (mockpeer).
Serve un server locale: python3 -m http.server 8765 dalla cartella del progetto."""
import asyncio, os, sys
from playwright.async_api import async_playwright
HERE = os.path.dirname(__file__)
MOCK = open(os.path.join(HERE, 'mockpeer.js')).read()
SHOTS = sys.argv[1] if len(sys.argv) > 1 else '.'
URL = 'http://localhost:8765/index.html'
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={'width': 390, 'height': 844})
        async def route(r):
            if 'peerjs' in r.request.url: await r.fulfill(body=MOCK, content_type='application/javascript')
            else: await r.abort()
        await ctx.route('https://**/*', route)
        # la libreria di rete ora sta accanto alla pagina (vendor/): anche lì si usa quella finta
        await ctx.route('**/vendor/peerjs.min.js', lambda r: r.fulfill(body=MOCK, content_type='application/javascript'))
        errs = []; fails = []
        def ok(c, m):
            print(('OK   ' if c else 'FAIL ') + m)
            if not c: fails.append(m)
        async def newpage():
            pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e))); await pg.goto(URL); return pg
        host = await newpage()
        await host.click('[data-act=host]'); await host.wait_for_timeout(300)
        code = (await host.inner_text('.code')).strip()
        # Anna sceglie il personaggio già in home
        a = await ctx.new_page(); a.on('pageerror', lambda e: errs.append(str(e)))
        await a.goto(URL + '?r=' + code)
        ok(await a.locator('.avpick .av.ch svg').count() == 1, 'home: anteprima del personaggio')
        await a.click('[data-act=avopen]'); await a.wait_for_timeout(200)
        ok(await a.locator('.avmodal .avopt').count() == 20, 'finestra: 20 personaggi')
        ok(await a.locator('.avmodal .colopt').count() == 12, 'finestra: 12 colori')
        await a.screenshot(path=os.path.join(SHOTS, 'av_picker.png'))
        box = await a.locator('.avmodal .mbox').bounding_box()
        ok(box['y'] >= 0 and box['y'] + box['height'] <= 844, 'finestra tutta dentro lo schermo')
        ok(await a.evaluate("Math.min(...[...document.querySelectorAll('.avopt')].map(e => e.getBoundingClientRect().width))") >= 44, 'personaggi abbastanza grandi da toccare')
        await a.click('.avopt[data-av=volpe]'); await a.click('.colopt[data-col="#7fb6ff"]'); await a.wait_for_timeout(100)
        ok(await a.locator('.avopt.on[data-av=volpe]').count() == 1 and await a.locator('.colopt.on[data-col="#7fb6ff"]').count() == 1, 'scelta evidenziata')
        await a.click('.avmodal [data-m=ok]'); await a.wait_for_timeout(100)
        ok(await a.locator('.avmodal').count() == 0, 'Fatto chiude la finestra')
        ok(await a.evaluate("document.querySelector('.avpick .av').style.getPropertyValue('--c')") == '#7fb6ff', 'home: anteprima aggiornata')
        await a.fill('#iname', 'Anna'); await a.click('[data-act=join]'); await host.wait_for_timeout(500)
        ok(await host.evaluate("Object.values(H.S.players)[0].av") == 'volpe' and await host.evaluate("Object.values(H.S.players)[0].color") == '#7fb6ff', 'l\'host riceve personaggio e colore all\'ingresso')
        # Bea entra senza scegliere: personaggio a caso, diverso
        await host.evaluate("H.S.settings.x = 1")
        bea = await ctx.new_page(); await bea.add_init_script("try { localStorage.removeItem('ph_av'); localStorage.removeItem('ph_col'); } catch (e) {}"); await bea.goto(URL + '?r=' + code); await bea.fill('#iname', 'Bea'); await bea.click('[data-act=join]'); await host.wait_for_timeout(500)
        ok(await host.locator('.plist .av.ch svg').count() >= 2, 'lobby host: personaggi nella lista')
        ok(await a.locator('.plist .av.ch svg').count() == 2, 'lobby giocatore: vede i personaggi di tutti')
        await a.screenshot(path=os.path.join(SHOTS, 'av_lobby.png'))
        # cambio in lobby
        await a.click('.avbtn'); await a.wait_for_timeout(150)
        await a.click('.avopt[data-av=robot]'); await a.click('.colopt[data-col="#6fe0a4"]'); await host.wait_for_timeout(300)
        ok(await host.evaluate("Object.values(H.S.players).find(p => p.name === 'Anna').av") == 'robot', 'cambio in lobby: arriva all\'host')
        ok(await bea.evaluate("P.view.avs.Anna") == 'robot' and await bea.evaluate("P.view.players.find(p => p.name === 'Anna').color") == '#6fe0a4', 'cambio in lobby: lo vedono gli altri')
        ok(await a.locator('.avmodal').count() == 1, 'la finestra resta aperta mentre arrivano gli aggiornamenti')
        # la partita parte: la finestra si chiude e non si cambia più
        await host.evaluate("H.sel='coco'; commit()"); await host.click('[data-act=start]'); await host.wait_for_timeout(400)
        ok(await a.locator('.avmodal').count() == 0, 'parte il gioco: la finestra si chiude')
        ok(await a.locator('[data-act=avopen]').count() == 0, 'durante la partita non c\'è il bottone per cambiare')
        await a.evaluate("P.conn.send({ t: 'avatar', av: 'gatto', col: '#ffc83a' })"); await host.wait_for_timeout(300)
        ok(await host.evaluate("Object.values(H.S.players).find(p => p.name === 'Anna').av") == 'robot', 'durante la partita l\'host ignora i cambi')
        ok(await a.locator('.scores .av.ch svg').count() == 2, 'barra dei punti con i personaggi')
        # valori non validi
        await host.evaluate("H.S.game=null; commit()"); await a.wait_for_timeout(300)
        await a.evaluate("P.conn.send({ t: 'avatar', av: '<img src=x>', col: 'red;background:url(x)' })"); await host.wait_for_timeout(300)
        ok(await host.evaluate("Object.values(H.S.players).find(p => p.name === 'Anna').av") == 'robot' and await host.evaluate("Object.values(H.S.players).find(p => p.name === 'Anna').color") == '#6fe0a4', 'personaggi e colori non validi rifiutati')
        # ricordato al rientro
        await a.reload(); await a.wait_for_timeout(600)
        ok(await a.evaluate("myAv().av") == 'robot', 'la scelta resta salvata sul telefono')
        # squadre: la squadra mostra l'iniziale, non un personaggio
        ok(await host.evaluate("av('Rossi', '#f00', '', true).includes('<svg')") is False, 'le squadre restano con l\'iniziale')
        ok(not errs, 'nessun errore JS ' + str(errs))
        await b.close()
        print('FALLITI:', fails if fails else 'nessuno')
        if not fails: print('TUTTO OK')
asyncio.run(main())
