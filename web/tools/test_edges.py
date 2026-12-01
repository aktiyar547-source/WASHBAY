import asyncio, os, sys, json, re
from playwright.async_api import async_playwright
R=sys.argv[1]; OUT=os.path.join(R,'test_out'); MODS={m['id']:m for m in json.load(open(os.path.join(R,'work/data/modules_en.json')))}
RES=[]
def rec(n,ok,d=''): RES.append({'test':n,'pass':bool(ok),'detail':d}); print(('PASS ' if ok else 'FAIL ')+n+(' — '+d if d else ''))
async def main():
  async with async_playwright() as p:
    br=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
    pg=await (await br.new_context(viewport={'width':400,'height':860})).new_page()
    errs=[]; pg.on('pageerror',lambda e: errs.append(str(e)))
    await pg.goto('file://'+R+'/dist/index.html')
    await pg.fill('#fSetup [name=p1]','Admin#1'); await pg.fill('#fSetup [name=p2]','Admin#1'); await pg.click('#fSetup button'); await pg.wait_for_selector('#fLogin')
    async def login(u,pw):
      await pg.fill('#fLogin [name=id]',u); await pg.fill('#fLogin [name=pw]',pw); await pg.click('#fLogin button'); await pg.wait_for_timeout(500)
    await login('ADMIN','Admin#1'); await pg.click('[data-act=person][data-id=MECRC513]'); await pg.click('[data-act=issuePw]'); await pg.wait_for_selector('#dlg:not([hidden])')
    tmp=re.search(r': ([A-Z2-9]{8})\.',await pg.inner_text('#dlg p')).group(1); await pg.click('#dlg .okb')
    # deadline in the past -> overdue
    await pg.fill('#dl','2026-11-01'); await pg.click('[data-act=saveDeadline]'); await pg.click('[data-act=signout]')
    await login('MECRC513',tmp); await pg.fill('#fChange [name=p1]','Manahar#1'); await pg.fill('#fChange [name=p2]','Manahar#1'); await pg.click('#fChange button'); await pg.wait_for_timeout(500)
    rec('overdue shown to staff', 'Overdue' in await pg.evaluate('document.body.textContent'))
    async def take(mid, ncorrect):
      await pg.evaluate('(id)=>{const b=document.createElement("button");b.dataset.act="open";b.dataset.id=id;document.body.appendChild(b);b.click();}',mid)
      m=MODS[mid]
      if await pg.locator('.toc [data-act=lesson][data-i="0"]').count():
        await pg.click('.toc [data-act=lesson][data-i="0"]')
        for i in range(1,len(m['lessons'])): await pg.click('.nav [data-act=lesson][data-i="%d"]'%i)
        await pg.click('[data-act=finishLessons]')
      else: await pg.click('[data-act=tab][data-tab=quiz]')
      if await pg.locator('#fQuiz').count()==0: return None
      for k,q in enumerate(m['quiz']):
        v=q['a'] if k<ncorrect else (q['a']+1)%4
        await pg.check(f'#fQuiz input[name=q{k}][value="{v}"]')
      await pg.click('#fQuiz button.big')
      t=await pg.evaluate("(()=>{const c=document.querySelector('main section.card');const r=c.querySelector('p.ok,p.err');return c.querySelector('h2').textContent+' | '+(r?(r.className=='ok'?'PASSRESULT ':'FAILRESULT ')+r.textContent:'')})()")
      await pg.click('[data-act=back]'); return t
    t=await take('M2',6); rec('M2 6/8 fails (pass mark 7)', 'FAILRESULT' in t, t)
    t=await take('M2',7); i=t.find('Your score'); rec('M2 7/8 passes', 'PASSRESULT' in t, t)
    t=await take('B6',7); rec('B6 (9 questions) 7/9 fails, pass mark 8', 'FAILRESULT' in t, t)
    t=await take('B6',8); rec('B6 8/9 passes', 'PASSRESULT' in t, t)
    for i in range(3): await take('M3',0)
    t=await take('M3',8)
    rec('4th attempt blocked when limit is 3', t is None, str(t))
    await pg.click('[data-act=signout]'); await login('ADMIN','Admin#1'); await pg.click('[data-act=person][data-id=MECRC513]')
    await pg.click('[data-act=resetQuiz][data-m=M3]'); await pg.click('[data-act=signoff][data-m=M3]')
    await pg.check('#fSign input[value="0"]'); await pg.check('#fSign input[value="2"]'); await pg.click('#fSign button'); await pg.wait_for_timeout(200)
    rec('admin practical sign-off saved', '2/5' in await pg.evaluate('document.body.textContent'))
    await pg.click('[data-act=signout]'); await login('MECRC513','Manahar#1')
    t=await take('M3',8); rec('after admin reset, staff can retake and pass', t and 'PASSRESULT' in t, t)
    await pg.evaluate('(id)=>{const b=document.createElement("button");b.dataset.act="open";b.dataset.id=id;document.body.appendChild(b);b.click();}','M3')
    await pg.click('[data-act=tab][data-tab=tasks]'); rec('staff sees signed-off tasks', (await pg.locator('.chip.st-passed').count())==2)
    # visual spot checks
    for mid,i in [('B6',8),('B16',1),('M6',4),('B6',11)]:
      await pg.click('[data-act=back]') if await pg.locator('[data-act=back]').count() else None
      await pg.evaluate('(id)=>{const b=document.createElement("button");b.dataset.act="open";b.dataset.id=id;document.body.appendChild(b);b.click();}',mid)
      await pg.click(f'.toc [data-act=lesson][data-i="{i}"]'); await pg.wait_for_timeout(150)
      await pg.screenshot(path=f'{OUT}/spot_{mid}_{i}.png',full_page=True)
    n_img=await pg.evaluate('Array.from(document.images).filter(i=>i.complete&&i.naturalWidth>0).length')
    rec('lesson photos decode', n_img>0, f'{n_img} images on B6 photo lesson')
    rec('no JS errors', not errs, str(errs[:3]))
    await br.close()
asyncio.run(main())
json.dump(RES,open(os.path.join(OUT,'test_edges.json'),'w'),indent=1); print(f"{sum(r['pass'] for r in RES)}/{len(RES)} passed")
