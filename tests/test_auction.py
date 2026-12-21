import asyncio
from playwright.async_api import async_playwright
MOCK=open(__import__('os').path.join(__import__('os').path.dirname(__file__),'mockpeer.js')).read()
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch()
    ctx=await b.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
    async def route(r):
      u=r.request.url
      if 'localhost' in u: await r.continue_()
      elif 'peerjs' in u: await r.fulfill(body=MOCK, content_type='application/javascript')
      else: await r.abort()
    await ctx.route('**/*', route)
    # la libreria di rete ora sta accanto alla pagina (vendor/): anche lì si usa quella finta
    await ctx.route('**/vendor/peerjs.min.js', lambda r: r.fulfill(body=MOCK, content_type='application/javascript'))
    errs=[]
    async def newpage(url='http://localhost:8765/index.html'):
      pg=await ctx.new_page(); pg.on('pageerror',lambda e:errs.append(str(e))); pg.on('dialog',lambda d:asyncio.ensure_future(d.accept()))
      await pg.goto(url); return pg
    host=await newpage()
    await host.tap('[data-act=host]'); await host.wait_for_timeout(300)
    code=(await host.inner_text('.code')).strip()
    pls=[]
    for n in ['Anna','Bea','Carlo']:
      pg=await newpage(f'http://localhost:8765/index.html?r={code}')
      await pg.fill('#iname',n); await pg.tap('[data-act=join]'); pls.append(pg)
    await host.wait_for_timeout(400)
    await host.evaluate("H.sel='auction'; commit()"); await host.wait_for_timeout(100)
    await host.select_option('[data-chg=auctionRounds]','5'); await host.select_option('[data-chg=auctionTimer]','30')
    await host.screenshot(path='a_lobby.png',full_page=True)
    await host.tap('[data-act=start]'); await host.wait_for_timeout(600)
    # Anna types partially, Bea submits -> Anna's input must survive
    await pls[0].tap('#aguess'); await pls[0].keyboard.type('12')
    await pls[1].fill('#aguess','90'); await pls[1].tap('[data-act=aguess]')
    await host.wait_for_timeout(300)
    val=await pls[0].input_value('#aguess'); foc=await pls[0].evaluate("document.activeElement.id")
    print('Anna input after update:',val,'focused:',foc)
    await pls[0].keyboard.type('0'); await pls[0].screenshot(path='a_guess.png',full_page=True)
    await pls[0].keyboard.press('Enter')
    await pls[1].screenshot(path='a_waiting.png',full_page=True)
    await pls[2].fill('#aguess','300'); await pls[2].tap('[data-act=aguess]')
    await host.wait_for_timeout(400)
    await pls[0].wait_for_timeout(800); print(await pls[0].evaluate('''[...document.querySelectorAll("*")].filter(e=>e.getBoundingClientRect().right>392).map(e=>e.tagName+"."+e.className+" "+Math.round(e.getBoundingClientRect().right)).slice(0,8)'''), await pls[0].evaluate('document.documentElement.scrollWidth'))
    await pls[0].screenshot(path='a_reveal.png',full_page=True)
    await host.screenshot(path='a_host_reveal.png',full_page=True)
    print((await host.inner_text('#app'))[:400])
    # round 2: timer expiry test with only one guess
    await host.tap('[data-act=hg][data-a=next]'); await host.wait_for_timeout(300)
    await pls[2].fill('#aguess','50'); await pls[2].tap('[data-act=aguess]')
    await host.screenshot(path='a_host_guess.png',full_page=True)
    await host.wait_for_timeout(31000)
    print('after timer phase:', 'Aggiudicato' in await pls[0].inner_text('#app'))
    for i in range(3):
      await host.tap('[data-act=hg][data-a=next]'); await host.wait_for_timeout(200)
      await host.tap('[data-act=hg][data-a=reveal]'); await host.wait_for_timeout(200)
    await host.tap('[data-act=hg][data-a=next]'); await host.wait_for_timeout(300)
    await pls[0].screenshot(path='a_over.png',full_page=True)
    print('errors',errs)
    await b.close()
asyncio.run(main())
