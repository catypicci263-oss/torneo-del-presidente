import asyncio, re
from playwright.async_api import async_playwright
MOCK=open(__import__('os').path.join(__import__('os').path.dirname(__file__),'mockpeer.js')).read()
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch()
    ctx=await b.new_context(viewport={'width':390,'height':844})
    async def route(r):
      if 'peerjs' in r.request.url: await r.fulfill(body=MOCK, content_type='application/javascript')
      else: await r.abort()
    await ctx.route('https://cdn.jsdelivr.net/**', route)
    # la libreria di rete ora sta accanto alla pagina (vendor/): anche lì si usa quella finta
    await ctx.route('**/vendor/peerjs.min.js', lambda r: r.fulfill(body=MOCK, content_type='application/javascript'))
    errs=[]
    async def newpage():
      pg=await ctx.new_page(); pg.on('pageerror',lambda e:errs.append(str(e))); pg.on('dialog',lambda d:asyncio.ensure_future(d.accept()))
      await pg.goto('http://localhost:8765/index.html'); return pg
    host=await newpage()
    await host.click('[data-act=host]'); await host.wait_for_timeout(300)
    code=(await host.inner_text('.code')).strip(); print('code',code)
    pls=[]
    for n in ['Anna','Bea','Carlo']:
      pg=await newpage(); await pg.goto(f'http://localhost:8765/index.html?r={code}')
      await pg.fill('#iname',n); await pg.click('[data-act=join]'); pls.append(pg)
    await host.wait_for_timeout(500)
    print(await host.inner_text('details'))
    await host.screenshot(path='host_lobby.png',full_page=True)
    await host.evaluate("H.sel='coco'; commit()")
    await host.click('[data-act=start]'); await host.wait_for_timeout(400)
    for pg in pls: print("---",(await pg.inner_text("#app"))[:300])
    print("HOST",(await host.inner_text("#app"))[:300])
    for r in range(4):
      # who is judge
      texts=[await pg.inner_text('#app') for pg in pls]
      judge=[pg for pg,t in zip(pls,texts) if 'sei tu il giudice' in t][0]
      for pg in pls:
        if pg is not judge:
          await pg.click('.hand .wcard >> nth=1')
          if not await pg.is_visible('[data-act=psubmit]'): await pg.click('.hand .wcard >> nth=2')
          await pg.click('[data-act=psubmit]')
      await host.wait_for_timeout(300)
      if r==0: await judge.screenshot(path='judge.png',full_page=True)
      await judge.click('.answers .wcard >> nth=0'); await judge.click('[data-act=ppick]')
      await host.wait_for_timeout(300)
      if r==0:
        await pls[0].screenshot(path='result.png',full_page=True); await host.screenshot(path='host_result.png',full_page=True)
      await host.click('[data-act=hg][data-a=next]'); await host.wait_for_timeout(300)
    await pls[1].screenshot(path='play.png',full_page=True)
    # carta nera a due spazi: si scelgono 2 carte in ordine, il giudice le vede entrambe
    await host.click('[data-act=hg][data-a=skip]') if await host.is_visible('[data-act=hg][data-a=skip]') else None
    await host.evaluate("H.S.game.black = 'Prima ___, poi ___. Il sabato sera perfetto.'; commit()"); await host.wait_for_timeout(300)
    texts=[await pg.inner_text('#app') for pg in pls]
    judge=[pg for pg,t in zip(pls,texts) if 'sei tu il giudice' in t][0]
    others=[pg for pg in pls if pg is not judge]
    fails=[]
    def ok(c,m): print(('OK   ' if c else 'FAIL ')+m); c or fails.append(m)
    pg=others[0]
    ok('gioca 2 carte' in (await pg.inner_text('.bcard')).lower(), 'pick 2: la carta nera dice di giocare 2 carte')
    await pg.click('.hand .wcard >> nth=0')
    ok(not await pg.is_visible('[data-act=psubmit]'), 'pick 2: con una carta sola non si può giocare')
    await pg.click('.hand .wcard >> nth=3')
    hand=await pg.evaluate('P.view.hand'); exp=[hand[0],hand[3]]
    fills=await pg.eval_on_selector_all('.bcard .fill','e=>e.map(x=>x.textContent)')
    ok(fills==exp, 'pick 2: le due carte vanno negli spazi nell\'ordine scelto')
    await pg.screenshot(path='pick2.png',full_page=True)
    await pg.click('[data-act=psubmit]')
    await others[1].click('.hand .wcard >> nth=1'); await others[1].click('.hand .wcard >> nth=2'); await others[1].click('[data-act=psubmit]')
    await host.wait_for_timeout(400)
    ok(await host.evaluate("H.S.game.phase")=='judge', 'pick 2: tutti hanno giocato, si passa al giudice')
    ok(await host.evaluate("Object.values(H.S.game.subs).every(c => c.length === 2)"), 'pick 2: ognuno ha giocato 2 carte')
    ok(await host.evaluate("Object.values(H.S.game.hands).every(h => h.length >= 5)"), 'pick 2: le carte giocate escono dalla mano')
    await judge.click('.answers .wcard >> nth=0'); await judge.click('[data-act=ppick]'); await host.wait_for_timeout(300)
    ok(len(await host.eval_on_selector_all('.bcard .fill','e=>e')) == 2, 'pick 2: la carta vincente mostra entrambe le risposte')
    await judge.screenshot(path='pick2_result.png',full_page=True)
    await host.click('[data-act=hg][data-a=next]'); await host.wait_for_timeout(300)
    ok(await host.evaluate("Object.values(H.S.game.hands).every(h => h.length === H.S.settings.handSize)"), 'pick 2: la mano torna piena')
    ok(not await host.evaluate("H.S.game.reveal.length"), 'pick 2: nuovo round pulito')
    print('FALLITI', fails)
    # disconnect test: close a player page, reconnect
    print(await host.inner_text('details'))
    print('errors',errs)
    await b.close()
asyncio.run(main())
