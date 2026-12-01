import asyncio, os, sys
from playwright.async_api import async_playwright
R=sys.argv[1]; OUT=os.path.join(R,'test_out')
async def main():
  async with async_playwright() as p:
    br=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
    pg=await (await br.new_context(viewport={'width':400,'height':800})).new_page()
    await pg.goto('file://'+R+'/dist/index.html')
    await pg.fill('#fSetup [name=p1]','Admin#1'); await pg.fill('#fSetup [name=p2]','Admin#1'); await pg.click('#fSetup button')
    await pg.wait_for_selector('#fLogin')
    # make a staff user with known password via app API
    await pg.evaluate('''async()=>{}''')
    await pg.fill('#fLogin [name=id]','ADMIN'); await pg.fill('#fLogin [name=pw]','Admin#1'); await pg.click('#fLogin button'); await pg.wait_for_selector('.tiles')
    await pg.click('[data-act=person][data-id=MECRC499]'); await pg.click('[data-act=issuePw]'); await pg.wait_for_selector('#dlg:not([hidden])')
    import re; tmp=re.search(r': ([A-Z2-9]{8})\.',await pg.inner_text('#dlg p')).group(1); await pg.click('#dlg .okb'); await pg.click('[data-act=signout]')
    await pg.fill('#fLogin [name=id]','MECRC499'); await pg.fill('#fLogin [name=pw]',tmp); await pg.click('#fLogin button'); await pg.wait_for_selector('#fChange')
    await pg.fill('#fChange [name=p1]','Kakeeto#1'); await pg.fill('#fChange [name=p2]','Kakeeto#1'); await pg.click('#fChange button'); await pg.wait_for_selector('.hero2')
    for lang in ['ur','ar','si','bn','hi','ne']:
      await pg.select_option('#langTop',lang); await pg.wait_for_timeout(100)
      if lang in ('ur','si'): await pg.screenshot(path=f'{OUT}/home_{lang}.png')
      await pg.evaluate('()=>{const b=document.createElement("button");b.dataset.act="open";b.dataset.id="M4";document.body.appendChild(b);b.click();}')
      await pg.click('.toc [data-act=lesson][data-i="0"]'); await pg.wait_for_timeout(100)
      await pg.screenshot(path=f'{OUT}/m4_{lang}.png')
      await pg.click('[data-act=back]')
    await br.close()
asyncio.run(main())
