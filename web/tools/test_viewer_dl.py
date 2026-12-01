import asyncio, sys, json
from playwright.async_api import async_playwright
R = sys.argv[1]
async def main():
    async with async_playwright() as p:
        br = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        pg = await (await br.new_context()).new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.add_init_script('''window.__saved=[];window.claude={use:(n)=>Promise.resolve(n==='downloads'?{save:(r)=>{window.__saved.push({f:r.filename,len:(r.data.length||r.data.byteLength),type:typeof r.data});return Promise.resolve({status:'saved'})}}:null)};''')
        await pg.goto('file://' + R + '/dist/index.html')
        await pg.fill('#fSetup [name=p1]', 'Admin#1'); await pg.fill('#fSetup [name=p2]', 'Admin#1'); await pg.click('#fSetup button')
        await pg.wait_for_selector('#fLogin'); await pg.fill('#fLogin [name=id]', 'ADMIN'); await pg.fill('#fLogin [name=pw]', 'Admin#1'); await pg.click('#fLogin button')
        await pg.wait_for_selector('.tiles'); await pg.click('[data-act=excel]'); await pg.click('[data-act=backupView]'); await pg.click('[data-act=backupFile]')
        await pg.wait_for_timeout(300)
        saved = await pg.evaluate('window.__saved')
        ok = len(saved) == 2 and saved[0]['f'].endswith('.xlsx') and saved[1]['f'].endswith('.wbb.json') and all(s['len'] > 100 for s in saved)
        print(('PASS' if ok and not errs else 'FAIL') + ' viewer downloads: Excel and backup go through claude.use("downloads")', json.dumps(saved), errs)
        await br.close()
asyncio.run(main())
