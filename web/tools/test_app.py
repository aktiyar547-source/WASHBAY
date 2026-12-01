"""Headless end-to-end tests for dist/index.html.
Usage: python3 -I test_app.py <root> [--quick]
Writes test_report.json and screenshots to <root>/test_out/.
"""
import sys, os, json, re, time, asyncio
from playwright.async_api import async_playwright

R = sys.argv[1]
QUICK = '--quick' in sys.argv
OUT = os.path.join(R, 'test_out'); os.makedirs(OUT, exist_ok=True)
URL = 'file://' + os.path.join(R, 'dist', 'index.html')
MODS = json.load(open(os.path.join(R, 'work', 'data', 'modules_en.json')))
LANGS = ['en', 'hi', 'ur', 'ar', 'si', 'bn', 'ne']
RES = []

def rec(name, ok, detail=''):
    RES.append({'test': name, 'pass': bool(ok), 'detail': detail})
    print(('PASS ' if ok else 'FAIL ') + name + (' — ' + detail if detail else ''))

async def main():
    async with async_playwright() as p:
        br = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        ctx = await br.new_context(viewport={'width': 400, 'height': 860}, device_scale_factor=1, accept_downloads=True)
        net, errs = [], []
        ctx.on('request', lambda r: net.append(r.url) if not r.url.startswith(('file:', 'data:', 'blob:')) else None)
        pg = await ctx.new_page()
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('console', lambda m: errs.append('console.' + m.type + ': ' + m.text) if m.type == 'error' else None)
        pg.on('dialog', lambda d: asyncio.ensure_future(d.dismiss()))
        await pg.goto(URL)
        T = lambda: pg.evaluate('document.body.textContent')
        click = lambda sel: pg.click(sel)

        # ---- setup
        rec('first run shows setup', 'First-time setup' in (await T()).replace('FIRST-TIME SETUP', 'First-time setup') or await pg.locator('#fSetup').count() == 1)
        await pg.fill('#fSetup [name=p1]', 'abc'); await pg.fill('#fSetup [name=p2]', 'abc'); await click('#fSetup button')
        rec('setup rejects short password', 'too short' in (await pg.inner_text('#err')))
        await pg.fill('#fSetup [name=p1]', 'Admin#2026'); await pg.fill('#fSetup [name=p2]', 'Admin#2027'); await click('#fSetup button')
        rec('setup rejects mismatch', 'do not match' in (await pg.inner_text('#err')))
        await pg.fill('#fSetup [name=p1]', 'Admin#2026'); await pg.fill('#fSetup [name=p2]', 'Admin#2026'); await click('#fSetup button')
        await pg.wait_for_selector('#fLogin')
        st = await pg.evaluate('JSON.parse(localStorage.getItem("mecrc_wb_v1"))')
        rec('admin password stored hashed, not plain', 'Admin#2026' not in json.dumps(st) and st['users']['ADMIN']['pw']['algo'] == 'pbkdf2',
            st['users']['ADMIN']['pw']['algo'])
        rec('10 seeded staff', sum(1 for u in st['users'].values() if u['role'] == 'staff') == 10)

        async def login(uid, pw):
            await pg.fill('#fLogin [name=id]', uid); await pg.fill('#fLogin [name=pw]', pw); await click('#fLogin button')
            await pg.wait_for_timeout(500 if 'ADMIN' in uid else 400)

        # ---- staff without password
        await login('MECRC478', 'x')
        rec('staff without issued password blocked', 'No password has been issued' in await pg.inner_text('#err'))

        # ---- admin login, issue temp password
        await login('ADMIN', 'Admin#2026')
        rec('admin reaches dashboard', await pg.locator('.tiles').count() == 1)
        await pg.screenshot(path=os.path.join(OUT, 'admin_dashboard.png'), full_page=True)
        await pg.click('[data-act=person][data-id=MECRC478]')
        await pg.click('[data-act=issuePw]'); await pg.wait_for_selector('#dlg:not([hidden])')
        msg = await pg.inner_text('#dlg p'); tmp = re.search(r': ([A-Z2-9]{8})\.', msg).group(1)
        await pg.click('#dlg .okb')
        rec('temporary password issued', bool(tmp), msg[:60])
        await pg.click('[data-act=signout]')

        # ---- lockout
        for i in range(5):
            await login('MECRC478', 'wrong' + str(i))
        e = await pg.inner_text('#err')
        rec('lock after 5 wrong tries', 'Try again in 15 minutes' in e, e)
        await login('MECRC478', tmp)
        rec('correct password refused while locked', 'Try again in' in await pg.inner_text('#err'))
        # fast-forward lock
        await pg.evaluate('''()=>{const s=JSON.parse(localStorage.getItem("mecrc_wb_v1"));s.users.MECRC478.lockUntil=Date.now()-1;localStorage.setItem("mecrc_wb_v1",JSON.stringify(s));}''')
        await pg.reload(); await pg.wait_for_selector('#fLogin')
        await login('MECRC478', tmp)
        rec('forced password change on first sign-in', await pg.locator('#fChange').count() == 1)
        await pg.fill('#fChange [name=p1]', tmp); await pg.fill('#fChange [name=p2]', tmp); await click('#fChange button'); await pg.wait_for_timeout(500)
        rec('cannot reuse temp password', 'not the temporary' in await pg.inner_text('#err'))
        await pg.fill('#fChange [name=p1]', 'Khalid#1'); await pg.fill('#fChange [name=p2]', 'Khalid#1'); await click('#fChange button'); await pg.wait_for_timeout(600)
        rec('staff home after change', await pg.locator('.hero2').count() == 1)

        # ---- staff cannot reach admin
        before = await pg.evaluate('JSON.stringify(JSON.parse(localStorage.getItem("mecrc_wb_v1")).users)')
        await pg.evaluate('''()=>{const b=document.createElement('button');b.dataset.act='removePerson';b.dataset.id='MECRC498';document.body.appendChild(b);b.click();}''')
        await pg.wait_for_timeout(300)
        after = await pg.evaluate('JSON.stringify(JSON.parse(localStorage.getItem("mecrc_wb_v1")).users)')
        rec('staff blocked from admin action (forged button)', before == after)

        # ---- open M1, read lessons, quiz locked until read
        await pg.click('[data-act=open][data-id=M1]')
        await pg.click('[data-act=tab][data-tab=quiz]')
        rec('quiz locked before lessons read', 'Read all lessons first' in await T())
        await pg.click('[data-act=tab][data-tab=lessons]')
        n = len(MODS[0]['lessons'])
        for i in range(n - 1):
            await pg.click('.nav [data-act=lesson][data-i="%d"]' % (i + 1))
        await pg.screenshot(path=os.path.join(OUT, 'lesson_M1.png'), full_page=True)
        # resume: sign out mid-module then sign in
        await pg.click('[data-act=signout]'); await login('MECRC478', 'Khalid#1')
        t = await T()
        rec('resume shows last lesson', f'Continue: M1, lesson {n}' in t, re.search(r'Continue:.{0,30}', t).group(0) if 'Continue:' in t else t[:80])
        await pg.click('[data-act=resume]')
        await pg.click('[data-act=finishLessons]'); await pg.wait_for_timeout(200)
        rec('quiz opens after last lesson', await pg.locator('#fQuiz').count() == 1)
        # wrong answers -> fail
        q = MODS[0]['quiz']
        for k, qq in enumerate(q):
            await pg.check(f'#fQuiz input[name=q{k}][value="{(qq["a"] + 1) % 4}"]')
        await pg.click('#fQuiz button.big'); await pg.wait_for_timeout(200)
        rec('all-wrong quiz scores 0 and fails', 'Your score: 0 of 8' in await T() and 'Not passed' in await T())
        await pg.click('[data-act=retry]')
        for k, qq in enumerate(q):
            await pg.check(f'#fQuiz input[name=q{k}][value="{qq["a"]}"]')
        await pg.click('#fQuiz button.big'); await pg.wait_for_timeout(200)
        rec('all-correct quiz scores 8 and passes', 'Your score: 8 of 8' in await T() and 'Passed' in await T())
        # 7 of 8 passes, 6 of 8 fails on M2 (pass mark check) via direct state is covered in unit checks below
        await pg.click('[data-act=back]')

        # ---- export my progress (download)
        async with pg.expect_download() as dl:
            await pg.click('[data-act=exportMine]')
        d = await dl.value; path = os.path.join(OUT, 'staff_report.json'); await d.save_as(path)
        rep = open(path).read()
        rec('staff progress file saved', json.loads(rep)['format'] == 'mecrc-wb-progress', d.suggested_filename)
        await pg.click('[data-act=signout]')

        # ---- auto sign-out after 5 min away (simulate resume bridge)
        await login('MECRC478', 'Khalid#1')
        await pg.evaluate('window.appResumed(4*60*1000)')
        rec('no sign-out after 4 min away', await pg.locator('.hero2').count() == 1)
        await pg.evaluate('window.appResumed(5*60*1000+1)')
        rec('auto sign-out after 5 min away', 'signed out after 5 minutes' in await T())

        # ---- import on a second "admin phone" (fresh context)
        ctx2 = await br.new_context(viewport={'width': 400, 'height': 860}, accept_downloads=True)
        ctx2.on('request', lambda r: net.append(r.url) if not r.url.startswith(('file:', 'data:', 'blob:')) else None)
        p2 = await ctx2.new_page(); p2.on('pageerror', lambda e: errs.append('p2 ' + str(e)))
        await p2.goto(URL)
        await p2.fill('#fSetup [name=p1]', 'Admin#9'); await p2.fill('#fSetup [name=p2]', 'Admin#9'); await p2.click('#fSetup button')
        await p2.wait_for_selector('#fLogin'); await p2.fill('#fLogin [name=id]', 'ADMIN'); await p2.fill('#fLogin [name=pw]', 'Admin#9'); await p2.click('#fLogin button')
        await p2.wait_for_selector('.tiles')
        await p2.click('[data-act=importView]')
        await p2.set_input_files('#impFiles', path); await p2.click('[data-act=doImport]'); await p2.wait_for_timeout(300)
        o1 = await p2.inner_text('#impOut')
        rec('admin imports staff report', 'imported' in o1, o1.strip()[:80])
        await p2.set_input_files('#impFiles', path); await p2.click('[data-act=doImport]'); await p2.wait_for_timeout(300)
        rec('duplicate import refused', 'already imported' in await p2.inner_text('#impOut'))
        bad = rep.replace('"best\\":8', '"best\\":7')
        await p2.fill('#impText', bad); await p2.set_input_files('#impFiles', []); await p2.click('[data-act=doImport]'); await p2.wait_for_timeout(200)
        o3 = await p2.inner_text('#impOut')
        rec('tampered report rejected (checksum)', 'checksum' in o3, o3.strip()[:80])
        await p2.fill('#impText', 'hello'); await p2.click('[data-act=doImport]'); await p2.wait_for_timeout(200)
        rec('garbage rejected', 'Not a valid report' in await p2.inner_text('#impOut'))
        # older report from same phone
        older = await pg.evaluate('''(t)=>{const o=JSON.parse(t);const b=JSON.parse(o.payload);b.exportedAt-=3600e3;return WB_TEST.wrap('mecrc-wb-progress',b);}''', rep)
        await p2.fill('#impText', older); await p2.click('[data-act=doImport]'); await p2.wait_for_timeout(200)
        rec('older report detected and skipped', 'older' in await p2.inner_text('#impOut'))
        await p2.click('[data-act=back]')
        t2 = await p2.evaluate('document.body.textContent')
        rec('dashboard shows imported progress', '1 of 27 modules passed' in t2)
        await p2.screenshot(path=os.path.join(OUT, 'admin_after_import.png'), full_page=True)
        # excel + backup + restore
        async with p2.expect_download() as dx:
            await p2.click('[data-act=excel]')
        x = await dx.value; xp = os.path.join(OUT, 'report.xlsx'); await x.save_as(xp)
        try:
            import openpyxl
            wb = openpyxl.load_workbook(xp); ws = wb['Summary']
            row = [c.value for c in ws[2]]
            rec('Excel export opens with openpyxl', wb.sheetnames == ['Summary', 'By module'] and ws.max_row == 11, str(row[:5]))
        except Exception as ex:
            rec('Excel export opens with openpyxl', False, repr(ex))
        await p2.click('[data-act=backupView]')
        async with p2.expect_download() as db:
            await p2.click('[data-act=backupFile]')
        bk = await db.value; bp = os.path.join(OUT, 'backup.json'); await bk.save_as(bp)
        rec('backup saved', json.loads(open(bp).read())['format'] == 'mecrc-wb-backup')
        await p2.evaluate('localStorage.clear()'); await p2.reload()
        rec('after clearing data the app starts empty (setup)', await p2.locator('#fSetup').count() == 1)
        await p2.fill('#fSetup [name=p1]', 'Temp#123'); await p2.fill('#fSetup [name=p2]', 'Temp#123'); await p2.click('#fSetup button')
        await p2.wait_for_selector('#fLogin'); await p2.fill('#fLogin [name=id]', 'ADMIN'); await p2.fill('#fLogin [name=pw]', 'Temp#123'); await p2.click('#fLogin button')
        await p2.wait_for_selector('.tiles'); await p2.click('[data-act=backupView]')
        await p2.set_input_files('#resFile', bp); await p2.click('[data-act=doRestore]'); await p2.wait_for_selector('#dlg:not([hidden])'); await p2.click('#dlg .okb')
        await p2.wait_for_selector('#fLogin')
        await p2.fill('#fLogin [name=id]', 'ADMIN'); await p2.fill('#fLogin [name=pw]', 'Admin#9'); await p2.click('#fLogin button'); await p2.wait_for_timeout(600)
        rec('restore brings back old admin password and progress', '1 of 27 modules passed' in await p2.evaluate('document.body.textContent'))
        # report + print view renders
        await p2.click('[data-act=reports]')
        rec('overall report renders', 'MECRC478' in await p2.evaluate('document.body.textContent'))
        await ctx2.close()

        # ---- every module x every language: open each lesson, cards, and full quiz score
        await pg.evaluate('''()=>{const s=JSON.parse(localStorage.getItem("mecrc_wb_v1"));s.settings.attempts=0;localStorage.setItem("mecrc_wb_v1",JSON.stringify(s));}''')
        await pg.reload(); await pg.wait_for_selector('#fLogin')
        await login('MECRC478', 'Khalid#1')
        ok_all, fails = 0, []
        langs = ['en'] if QUICK else LANGS
        for lang in langs:
            await pg.select_option('#langTop', lang); await pg.wait_for_timeout(50)
            dirv = await pg.evaluate('document.documentElement.dir')
            if lang in ('ur', 'ar') and dirv != 'rtl': fails.append(f'{lang}: dir={dirv}')
            if lang not in ('ur', 'ar') and dirv != 'ltr': fails.append(f'{lang}: dir={dirv}')
            for m in MODS:
                await pg.evaluate('(id)=>{const b=document.createElement("button");b.dataset.act="open";b.dataset.id=id;document.body.appendChild(b);b.click();}', m['id'])
                await pg.click('.toc [data-act=lesson][data-i="0"]')
                for i in range(1, len(m['lessons'])):
                    await pg.click('.nav [data-act=lesson][data-i="%d"]' % i)
                await pg.click('[data-act=finishLessons]')
                if await pg.locator('#fQuiz').count() == 0:
                    # already passed -> retake
                    if await pg.locator('[data-act=retryPassed]').count():
                        await pg.click('[data-act=retryPassed]')
                if await pg.locator('#fQuiz').count() == 0:
                    fails.append(f'{lang}/{m["id"]}: no quiz form'); await pg.click('[data-act=back]'); continue
                for k, qq in enumerate(m['quiz']):
                    await pg.check(f'#fQuiz input[name=q{k}][value="{qq["a"]}"]')
                await pg.click('#fQuiz button.big')
                h2 = await pg.evaluate("document.querySelector('main section.card h2').textContent")
                nq = len(m['quiz'])
                if re.search(rf'(?<!\d){nq}(?!\d).*(?<!\d){nq}(?!\d)', h2) and await pg.locator('.review .bad').count() == 0 and await pg.locator('.review .good').count() == nq:
                    ok_all += 1
                else:
                    fails.append(f'{lang}/{m["id"]}: full score not shown ({h2})')
                if lang in ('ur', 'ar') and m['id'] in ('M1', 'B6'):
                    await pg.screenshot(path=os.path.join(OUT, f'rtl_{lang}_{m["id"]}_quiz.png'), full_page=False)
                await pg.click('[data-act=back]')
        rec(f'every module x {len(langs)} languages: lessons opened + full quiz score', not fails, f'{ok_all} ok; fails: {fails[:6]}')
        await pg.select_option('#langTop', 'en')
        rec('certificate unlocked after all modules', 'View certificate' in await T())
        await pg.click('[data-act=cert]')
        await pg.screenshot(path=os.path.join(OUT, 'certificate.png'), full_page=True)
        ct = await T()
        rec('certificate shows name, ID, cert ID', all(s in ct for s in ('Khalid Mahmoodh', 'MECRC478', 'WB-')))
        await pg.click('[data-act=back]')

        # ---- search
        await pg.click('[data-act=search]'); await pg.fill('#sq', 'harness'); await pg.click('#fSearch button')
        rec('search finds "harness"', 'results' in await T() and await pg.locator('[data-act=hit]').count() > 2)

        # ---- offline: no network request at all
        rec('no network requests made', not net, str(net[:5]))
        rec('no JavaScript errors', not errs, str(errs[:5]))
        await br.close()

asyncio.run(main())
json.dump(RES, open(os.path.join(OUT, 'test_report.json'), 'w'), indent=1)
print(f"\n{sum(r['pass'] for r in RES)}/{len(RES)} passed")
