"""Real local Django and Chromium; delay a genuine pre-send snapshot."""
import asyncio,json,os,sys
from pathlib import Path
from urllib.parse import urlparse
from playwright.async_api import async_playwright,expect
D=Path(os.environ['MAKOLO_RECIPE_OUTPUT'])
D.mkdir(parents=True,exist_ok=True)
fixture=json.loads(Path(os.environ['MAKOLO_FIXTURE_JSON']).read_text().splitlines()[-1])
point, conv=fixture['point'],fixture['conversation']
base=os.environ['PLAYWRIGHT_BASE_URL']
assert urlparse(base).scheme=='http' and urlparse(base).hostname in ('127.0.0.1','localhost'), 'Recette locale exclusivement'
tag=sys.argv[1]
body='Q08 test synthétique rattrapage '+tag
async def main():
    ready=asyncio.Event();release=asyncio.Event()
    held=False; arm=False; events=[]; errors=[]
    async with async_playwright() as pw:
        browser=await pw.chromium.launch(executable_path=os.environ['MAKOLO_HEADLESS_CHROMIUM'],headless=True,args=['--no-sandbox','--disable-dev-shm-usage','--disable-gpu','--no-zygote'])
        context=await browser.new_context(base_url=base,viewport={'width':1440,'height':900},locale='fr-FR')
        async def handle(route):
            nonlocal held
            url=urlparse(route.request.url)
            if url.hostname not in ('127.0.0.1','localhost') or url.port!=urlparse(base).port:
                await route.abort('blockedbyclient');return
            if arm and not held and '/points/'+point+'/entries/sync/' in url.path and route.request.method=='GET':
                held=True
                response=await route.fetch()
                data=await response.json()
                events.append(['held_pre_send_snapshot',data['next_version']])
                ready.set()
                try: await asyncio.wait_for(release.wait(),10)
                finally: await route.fulfill(response=response)
            else: await route.continue_()
        await context.route('**/*',handle)
        page=await context.new_page()
        page.on('pageerror',lambda err: errors.append(str(err)[:160]))
        await page.goto('/login/')
        await page.locator('input[name=username],input[name=login],input[name=identifier],input[name=email]').first.fill(os.environ['MAKOLO_TEST_EMAIL'])
        await page.locator('input[type=password]').first.fill(os.environ['MAKOLO_TEST_PASSWORD'])
        await page.get_by_role('button',name='Se connecter').click()
        await page.locator('.mk-messaging-launch').click()
        await page.locator('#mk-messaging-panel [data-conversation="'+conv+'"]').click()
        win=page.locator('.mk-messaging-windows .mk-exchange-window').first
        await expect(win.get_by_role('textbox',name='Message',exact=True)).to_be_visible()
        await expect(win.get_by_text(os.environ['MAKOLO_EXISTING_MESSAGE'],exact=True)).to_be_visible()
        await page.wait_for_timeout(600)
        arm=True
        await page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        await asyncio.wait_for(ready.wait(),10)
        await win.get_by_role('textbox',name='Message',exact=True).fill(body)
        async with page.expect_response(lambda r:r.request.method=='POST' and ('/points/'+point+'/entries/') in r.url) as send_info:
            await win.get_by_role('button',name='Envoyer',exact=True).click()
        ack=await send_info.value
        data=await ack.json()
        assert ack.status==200 and data['status']=='confirmed' and data['entry']['body']==body
        events.append(['owner_ack',data['sequence'],data['stream_version']])
        await expect(win.get_by_role('textbox',name='Message',exact=True)).to_have_value('')
        release.set()
        try:
            await expect(win.get_by_text(body,exact=True)).to_be_visible(timeout=5000)
            visible=True
        except AssertionError: visible=False
        result={'tag':tag,'events':events,'visible_within_5s':visible,'matching_bubbles':await win.get_by_text(body,exact=True).count(),'page_errors':errors}
        (D/(tag+'.json')).write_text(json.dumps(result,indent=2))
        print(json.dumps(result))
        await browser.close()
        assert visible and not errors
asyncio.run(main())
