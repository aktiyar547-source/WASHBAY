/* MECRC Wash Bay Training — offline app. No network requests. */
'use strict';
(function () {
const APP_VERSION = '1.1.0';
const MODS = window.WB_MODS;            // English master modules
const PACKS = window.WB_PACKS || {};    // {lang: {modId: translatedModule}}
const STR = window.WB_STR;              // {lang: {key: text}}
const IMG = window.WB_IMG || {};        // {file: dataURI}
const AUDIO = window.WB_AUDIO || {};    // {lang: {"M1-0": "audio/hi/M1-0.mp3"}}
const LANGS = [['en', 'English'], ['hi', 'हिन्दी'], ['ur', 'اردو'], ['ar', 'العربية'], ['si', 'සිංහල'], ['bn', 'বাংলা'], ['ne', 'नेपाली']];
const RTL = { ur: 1, ar: 1 };
const KEY = 'mecrc_wb_v1';
const LOCK_FAILS = 5, LOCK_MS = 15 * 60e3, AWAY_MS = 5 * 60e3, PBKDF2_ITER = 120000;
const ADMIN_ID = 'ADMIN';
const SEED = [['MECRC478', 'Khalid Mahmoodh'], ['MECRC498', 'John Taah Apraku'], ['MECRC499', 'Kakeeto Hamuza'],
  ['MECRC513', 'Manahar Yogi'], ['MECRC516', 'Derrickkwame'], ['MECRC557', 'Muhammad Salman'],
  ['MECRC605', 'Prashad Indika Wasala'], ['MECRC621', 'Bholanatn'], ['MECRC624', 'S D Gayan'], ['MECRC627', 'Emmanuel Owusu']];

/* ---------------- storage ---------------- */
let S = null, mem = null;
function storageOK() { try { localStorage.setItem('_t', '1'); localStorage.removeItem('_t'); return true; } catch (e) { return false; } }
const HAS_LS = storageOK();
function load() {
  let raw = null;
  try { raw = HAS_LS ? localStorage.getItem(KEY) : mem; } catch (e) { raw = mem; }
  if (raw) { try { return JSON.parse(raw); } catch (e) { console.error('corrupt state', e); } }
  return null;
}
function save() { const raw = JSON.stringify(S); try { if (HAS_LS) localStorage.setItem(KEY, raw); else mem = raw; } catch (e) { mem = raw; toast('Storage full or blocked: ' + e.message); } }
function freshState() {
  const st = { v: 1, device: { id: rid(8), created: now() }, settings: { attempts: 3, theme: 'auto', lang: 'en' },
    users: {}, progress: {}, imports: {}, log: [] };
  st.users[ADMIN_ID] = { id: ADMIN_ID, name: 'Akhtiyar Khan', role: 'admin', pw: null, mustChange: false, fails: 0, lockUntil: 0, lang: 'en' };
  SEED.forEach(([id, name]) => { st.users[id] = { id, name, role: 'staff', pw: null, mustChange: true, fails: 0, lockUntil: 0, lang: 'en', deadline: '' }; });
  return st;
}
function now() { return Date.now(); }
function rid(n) { const a = new Uint8Array(n); (window.crypto || {}).getRandomValues ? crypto.getRandomValues(a) : a.forEach((_, i) => a[i] = Math.random() * 256 | 0); return Array.from(a, b => b.toString(16).padStart(2, '0')).join('').slice(0, n * 2); }
function logEv(what) { S.log.push([now(), session ? session.id : '-', what]); if (S.log.length > 500) S.log.splice(0, S.log.length - 500); }

/* ---------------- sha256 (sync, for checksums and fallback) ---------------- */
function sha256(str) {
  const b = new TextEncoder().encode(str);
  const K = [0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
  const H = [0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19];
  const l = b.length, nb = ((l + 9 + 63) >> 6) << 6, m = new Uint8Array(nb);
  m.set(b); m[l] = 0x80; const bits = l * 8;
  const dv = new DataView(m.buffer); dv.setUint32(nb - 4, bits >>> 0); dv.setUint32(nb - 8, Math.floor(bits / 4294967296));
  const w = new Uint32Array(64);
  for (let o = 0; o < nb; o += 64) {
    for (let i = 0; i < 16; i++) w[i] = dv.getUint32(o + i * 4);
    for (let i = 16; i < 64; i++) { const x = w[i - 15], y = w[i - 2];
      const s0 = ((x >>> 7) | (x << 25)) ^ ((x >>> 18) | (x << 14)) ^ (x >>> 3);
      const s1 = ((y >>> 17) | (y << 15)) ^ ((y >>> 19) | (y << 13)) ^ (y >>> 10);
      w[i] = (w[i - 16] + s0 + w[i - 7] + s1) >>> 0; }
    let [a, bb, c, d, e, f, g, h] = H;
    for (let i = 0; i < 64; i++) {
      const S1 = ((e >>> 6) | (e << 26)) ^ ((e >>> 11) | (e << 21)) ^ ((e >>> 25) | (e << 7));
      const t1 = (h + S1 + ((e & f) ^ (~e & g)) + K[i] + w[i]) >>> 0;
      const S0 = ((a >>> 2) | (a << 30)) ^ ((a >>> 13) | (a << 19)) ^ ((a >>> 22) | (a << 10));
      const t2 = (S0 + ((a & bb) ^ (a & c) ^ (bb & c))) >>> 0;
      h = g; g = f; f = e; e = (d + t1) >>> 0; d = c; c = bb; bb = a; a = (t1 + t2) >>> 0; }
    H[0] = (H[0] + a) >>> 0; H[1] = (H[1] + bb) >>> 0; H[2] = (H[2] + c) >>> 0; H[3] = (H[3] + d) >>> 0;
    H[4] = (H[4] + e) >>> 0; H[5] = (H[5] + f) >>> 0; H[6] = (H[6] + g) >>> 0; H[7] = (H[7] + h) >>> 0;
  }
  return H.map(x => x.toString(16).padStart(8, '0')).join('');
}

/* ---------------- passwords ---------------- */
async function hashPw(pw, salt, algo) {
  if (algo === 'pbkdf2' && window.crypto && crypto.subtle) {
    const k = await crypto.subtle.importKey('raw', new TextEncoder().encode(pw), 'PBKDF2', false, ['deriveBits']);
    const bits = await crypto.subtle.deriveBits({ name: 'PBKDF2', salt: new TextEncoder().encode(salt), iterations: PBKDF2_ITER, hash: 'SHA-256' }, k, 256);
    return Array.from(new Uint8Array(bits), x => x.toString(16).padStart(2, '0')).join('');
  }
  let h = salt + ':' + pw; for (let i = 0; i < 3000; i++) h = sha256(h + salt); return h;
}
async function makePw(pw) {
  const algo = (window.crypto && crypto.subtle) ? 'pbkdf2' : 'sha256x3000';
  const salt = rid(16);
  return { algo, salt, hash: await hashPw(pw, salt, algo) };
}
async function checkPw(u, pw) { if (!u.pw) return false; return (await hashPw(pw, u.pw.salt, u.pw.algo)) === u.pw.hash; }
function tempPassword() { const c = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'; const a = new Uint8Array(8); crypto.getRandomValues(a); return Array.from(a, x => c[x % c.length]).join(''); }

/* ---------------- i18n ---------------- */
let L = 'en';
function t(k, v) { let s = (STR[L] && STR[L][k]) || STR.en[k] || k; if (v) for (const x in v) s = s.split('{' + x + '}').join(v[x]); return s; }
function setLang(l) {
  L = STR[l] ? l : 'en';
  document.documentElement.lang = L; document.documentElement.dir = RTL[L] ? 'rtl' : 'ltr';
}
function modOf(id) { return MODS.find(m => m.id === id); }
function content(id) { // module in current language, with flags
  const en = modOf(id);
  const p = PACKS[L] && PACKS[L][id];
  if (L === 'en') return { m: en, tr: 'en' };
  if (!p) return { m: en, tr: 'none' };
  return { m: p, tr: 'mt' };
}

/* ---------------- progress ---------------- */
function P(uid) { if (!S.progress[uid]) S.progress[uid] = { mods: {}, last: null, lastAt: 0, updated: 0 }; return S.progress[uid]; }
function MP(uid, mid) { const p = P(uid); if (!p.mods[mid]) p.mods[mid] = { read: [], tries: [], best: -1, passedAt: 0, signed: [], lesson: 0 }; return p.mods[mid]; }
function touch(uid) { const p = P(uid); p.lastAt = now(); p.updated = now(); }
function modStatus(uid, mid) {
  const m = modOf(mid), mp = (P(uid).mods[mid]) || null;
  if (!mp) return 'new';
  if (mp.passedAt) return 'passed';
  const lim = S.settings.attempts | 0;
  if (lim && mp.tries.length >= lim) return 'blocked';
  if (mp.read.length >= m.lessons.length) return mp.tries.length ? 'failed' : 'quiz';
  return (mp.read.length || mp.lesson) ? 'progress' : 'new';
}
function passedCount(uid) { return MODS.filter(m => modStatus(uid, m.id) === 'passed').length; }
function overallPct(uid) {
  let done = 0, tot = 0;
  MODS.forEach(m => { const mp = P(uid).mods[m.id]; tot += m.lessons.length + 1; if (mp) done += Math.min(mp.read.length, m.lessons.length) + (mp.passedAt ? 1 : 0); });
  return Math.round(done * 100 / tot);
}
function allPassed(uid) { return passedCount(uid) === MODS.length; }
function completedAt(uid) { return allPassed(uid) ? Math.max(...MODS.map(m => P(uid).mods[m.id].passedAt)) : 0; }
function certId(uid) { return 'WB-' + sha256(uid + '|' + completedAt(uid) + '|' + S.device.id).slice(0, 10).toUpperCase(); }
function isOverdue(uid) { const u = S.users[uid]; return !!(u.deadline && !allPassed(uid) && new Date(u.deadline + 'T23:59:59').getTime() < now()); }
function avgBest(uid) { const xs = MODS.map(m => P(uid).mods[m.id]).filter(x => x && x.best >= 0).map((x, i) => x.best); if (!xs.length) return null;
  let s = 0, n = 0; MODS.forEach(m => { const x = P(uid).mods[m.id]; if (x && x.best >= 0) { s += x.best / m.quiz.length; n++; } }); return Math.round(s * 100 / n); }

/* ---------------- session ---------------- */
let session = null, view = { name: 'login' }, stack = [], hiddenAt = 0, flash = '';
function staffIds() { return Object.keys(S.users).filter(id => S.users[id].role === 'staff').sort(); }
function go(name, params, replace) { if (!replace && view) stack.push(view); view = Object.assign({ name }, params || {}); render(); window.scrollTo(0, 0); }
function back() { if (stack.length) { view = stack.pop(); render(); return true; } return false; }
window.appBack = function () { if (!session) return false; if (view.name === 'home' || view.name === 'admin') return false; return back(); };
function signOut(msg) { if (session) logEv('signout'); session = null; stack = []; view = { name: 'login' }; flash = msg || ''; setLang(S.settings.lang || 'en'); save(); render(); }
function awayCheck(ms) { if (session && ms >= AWAY_MS) signOut(t('autoLogout')); }
document.addEventListener('visibilitychange', () => { if (document.hidden) hiddenAt = now(); else if (hiddenAt) { awayCheck(now() - hiddenAt); hiddenAt = 0; } });
window.appResumed = function (msAway) { awayCheck(+msAway || 0); };

/* ---------------- helpers ---------------- */
function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c])); }
function fmtDate(ms) { if (!ms) return t('never'); const d = new Date(ms); return d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' }) + ' ' + d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' }); }
function fmtDay(ms) { return ms ? new Date(ms).toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' }) : '—'; }
function bar(pct) { return `<div class="bar" role="progressbar" aria-valuenow="${pct}" aria-valuemin="0" aria-valuemax="100"><span style="width:${pct}%"></span></div>`; }
function chip(st) { return `<span class="chip st-${st}">${esc(t('status_' + st))}</span>`; }
let toastT = 0;
function toast(msg) { const el = document.getElementById('toast'); el.textContent = msg; el.hidden = false; clearTimeout(toastT); toastT = setTimeout(() => el.hidden = true, 3500); }
function langSelect(id) { return `<select id="${id}" class="langsel" aria-label="${esc(t('lang'))}">${LANGS.map(([c, n]) => `<option value="${c}" ${c === L ? 'selected' : ''}>${esc(n)}</option>`).join('')}</select>`; }
function header(title, opts) {
  opts = opts || {};
  return `<header class="top"><div class="brand">${opts.back ? `<button class="iconbtn" data-act="back" aria-label="${esc(t('back'))}">${RTL[L] ? '→' : '←'}</button>` : ''}<div class="ttl"><small>MECRC</small>${esc(title)}</div></div>
  <div class="tools">${session ? `<button class="iconbtn" data-act="search" aria-label="${esc(t('search'))}">⌕</button>` : ''}${langSelect('langTop')}${session ? `<button class="btn ghost small" data-act="signout">${esc(t('signOut'))}</button>` : ''}</div></header>`;
}
function trNotice(tr) { if (tr === 'mt') return `<p class="note warn">${esc(t('mtNotice'))}</p>`; if (tr === 'none') return `<p class="note">${esc(t('notTranslated'))}</p>`; return ''; }
/* Claude artifact viewer: file saves go through its downloads capability (plain download links are blocked there). */
let VIEWER_DL = null;
try { if (window.claude && typeof window.claude.use === 'function') window.claude.use('downloads').then(d => { VIEWER_DL = d; }, () => { }); } catch (e) { }
function viewerSave(name, data) {
  VIEWER_DL.save({ filename: name, data }).then(() => toast(t('saved')), e => { if (!e || e.code !== 'declined') toast('Could not save: ' + ((e && (e.message || e.code)) || 'unavailable')); });
}
function dl(name, text, mime) {
  if (window.AndroidBridge && AndroidBridge.saveFile) { AndroidBridge.saveFile(name, text, mime || 'text/plain'); return; }
  if (VIEWER_DL) { viewerSave(name, text); return; }
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([text], { type: mime || 'text/plain' })); a.download = name; document.body.appendChild(a); a.click();
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
}
function dlBytes(name, bytes, mime) {
  if (window.AndroidBridge && AndroidBridge.saveFileBase64) { let s = ''; bytes.forEach(b => s += String.fromCharCode(b)); AndroidBridge.saveFileBase64(name, btoa(s), mime); return; }
  if (VIEWER_DL) { viewerSave(name, bytes); return; }
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([bytes], { type: mime })); a.download = name; document.body.appendChild(a); a.click();
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
}
function doPrint() { if (window.AndroidBridge && AndroidBridge.print) AndroidBridge.print(document.title); else window.print(); }
function copyText(txt) {
  if (window.AndroidBridge && AndroidBridge.copy) { AndroidBridge.copy(txt); toast(t('copied')); return; }
  if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(txt).then(() => toast(t('copied')), () => fallbackCopy(txt)); else fallbackCopy(txt);
}
function fallbackCopy(txt) { const ta = document.createElement('textarea'); ta.value = txt; document.body.appendChild(ta); ta.select(); try { document.execCommand('copy'); toast(t('copied')); } catch (e) { } ta.remove(); }
function stamp() { const d = new Date(); return d.getFullYear() + String(d.getMonth() + 1).padStart(2, '0') + String(d.getDate()).padStart(2, '0') + '-' + String(d.getHours()).padStart(2, '0') + String(d.getMinutes()).padStart(2, '0'); }

/* ---------------- block renderer ---------------- */
function img(src, alt) { const u = IMG[src]; return u ? `<img src="${u}" alt="${esc(alt || '')}" loading="lazy">` : ''; }
function renderBlocks(blocks) {
  return blocks.map(b => {
    switch (b.t) {
      case 'p': return b.b ? `<p><strong>${esc(b.b)}</strong><br>${esc(b.x)}</p>` : `<p>${esc(b.x)}</p>`;
      case 'h': return `<h4>${esc(b.x)}</h4>`;
      case 'ul': return `<ul>${b.items.map(i => `<li>${esc(i)}</li>`).join('')}</ul>`;
      case 'num': return `<div class="num"><span>${esc(b.n)}</span><div><strong>${esc(b.x)}</strong>${b.sub.map(s => `<br>${esc(s)}`).join('')}</div></div>`;
      case 'table': return `<div class="tw"><table>${b.rows.map((r, i) => `<tr>${r.map(c => i ? `<td>${esc(c)}</td>` : `<th>${esc(c)}</th>`).join('')}</tr>`).join('')}</table></div>`;
      case 'img': return `<figure>${img(b.src)}</figure>`;
      case 'note': return `<p class="note warn">${esc(b.x)}</p>`;
      case 'equip': return `<div class="equip">${img(b.src, b.name)}<div><span class="eqn">${esc(b.n)}</span><strong>${esc(b.name)}</strong><br><span class="muted">${esc(t('eqOften'))}:</span> ${esc(b.often)}<br><span class="muted">${esc(t('eqWho'))}:</span> ${esc(b.who)}</div></div>`;
    }
    return '';
  }).join('');
}

/* ---------------- views ---------------- */
const V = {};
V.setup = () => `${header(t('app'))}<main class="wrap narrow"><h1>${esc(t('setupTitle'))}</h1><p class="lead">${esc(t('setupText'))}</p>
  <form id="fSetup" class="card stack"><label>${esc(t('userId'))}<input value="${ADMIN_ID}" disabled></label>
  <label>${esc(t('newPassword'))}<input type="password" name="p1" autocomplete="new-password" required></label>
  <label>${esc(t('confirmPassword'))}<input type="password" name="p2" autocomplete="new-password" required></label>
  <p class="muted small">${esc(t('pwRules'))}</p><p class="err" id="err"></p><button class="btn big">${esc(t('save'))}</button></form>
  <p class="note">${esc(t('offlineNote'))}</p></main>`;
V.login = () => `${header(t('app'))}<main class="wrap narrow"><div class="hero"><h1>${esc(t('app'))}</h1><p class="muted">${esc(t('company'))}</p></div>
  ${flash ? `<p class="note warn">${esc(flash)}</p>` : ''}
  <form id="fLogin" class="card stack"><label>${esc(t('userId'))}<input name="id" autocapitalize="characters" autocomplete="username" required list="ids"></label>
  <datalist id="ids">${Object.keys(S.users).map(id => `<option value="${esc(id)}">${esc(S.users[id].name)}</option>`).join('')}</datalist>
  <label>${esc(t('password'))}<input type="password" name="pw" autocomplete="current-password" required></label>
  <p class="err" id="err" role="alert"></p><button class="btn big">${esc(t('signIn'))}</button></form>
  <p class="muted small center">v${APP_VERSION} · ${esc(t('device'))} ${esc(S.device.id)}</p></main>`;
V.changepw = () => `${header(t('changePwTitle'))}<main class="wrap narrow"><p class="lead">${esc(t('changePwText'))}</p>
  <form id="fChange" class="card stack"><label>${esc(t('newPassword'))}<input type="password" name="p1" autocomplete="new-password" required></label>
  <label>${esc(t('confirmPassword'))}<input type="password" name="p2" autocomplete="new-password" required></label>
  <p class="muted small">${esc(t('pwRules'))}</p><p class="err" id="err" role="alert"></p><button class="btn big">${esc(t('save'))}</button></form></main>`;

function resumeTarget(uid) {
  const p = P(uid);
  if (p.last && modOf(p.last) && modStatus(uid, p.last) !== 'passed') return p.last;
  const m = MODS.find(m => modStatus(uid, m.id) !== 'passed'); return m ? m.id : null;
}
function modRow(uid, m) {
  const c = content(m.id).m, st = modStatus(uid, m.id), mp = P(uid).mods[m.id];
  const pct = mp ? Math.round((Math.min(mp.read.length, m.lessons.length) + (mp.passedAt ? 1 : 0)) * 100 / (m.lessons.length + 1)) : 0;
  return `<button class="mod" data-act="open" data-id="${m.id}"><span class="code">${m.id}</span><span class="mt"><strong>${esc(c.title)}</strong>${bar(pct)}</span>${chip(st)}</button>`;
}
V.home = () => {
  const uid = session.id, u = S.users[uid], pc = passedCount(uid), pct = overallPct(uid), r = resumeTarget(uid);
  const rm = r && MP(uid, r);
  const remaining = MODS.filter(m => modStatus(uid, m.id) !== 'passed');
  return `${header(t('app'))}<main class="wrap">
  <section class="card hero2"><p class="eyebrow">${esc(t('hello', { name: u.name }))}</p><h1>${esc(t('overall'))}: <bdi>${pct}%</bdi></h1>${bar(pct)}
  <p>${esc(t('modulesPassed', { a: pc, b: MODS.length }))}</p>
  <p class="${isOverdue(uid) ? 'err' : 'muted'}">${esc(t('deadline'))}: ${u.deadline ? esc(fmtDay(new Date(u.deadline).getTime())) + (isOverdue(uid) ? ' — ' + esc(t('overdue')) : '') : esc(t('noDeadline'))}</p>
  ${r ? `<button class="btn big" data-act="resume" data-id="${r}">${esc(rm && (rm.lesson || rm.read.length) ? t('continueWhere', { m: r, l: Math.min(rm.lesson + 1, modOf(r).lessons.length) }) : t('start') + ': ' + r)}</button>`
       : `<p class="ok">${esc(t('allDone'))}</p><button class="btn big" data-act="cert">${esc(t('viewCertificate'))}</button>`}
  </section>
  ${remaining.length ? `<section><h2>${esc(t('remaining'))} (${remaining.length})</h2><p class="muted">${remaining.map(m => m.id).join(', ')}</p></section>` : ''}
  <section><h2>${esc(t('trackM'))}</h2><div class="list">${MODS.filter(m => m.track === 'M').map(m => modRow(uid, m)).join('')}</div></section>
  <section><h2>${esc(t('trackB'))}</h2><div class="list">${MODS.filter(m => m.track === 'B').map(m => modRow(uid, m)).join('')}</div></section>
  <section class="card stack"><h2>${esc(t('sendProgress'))}</h2><p class="muted">${esc(t('sendProgressText'))}</p>
  <div class="row"><button class="btn" data-act="exportMine">${esc(t('saveFile'))}</button><button class="btn ghost" data-act="copyMine">${esc(t('copyText'))}</button></div></section>
  <section class="card stack"><h2>${esc(t('certificate'))}</h2>${allPassed(uid) ? `<button class="btn" data-act="cert">${esc(t('viewCertificate'))}</button>` : `<p class="muted">${esc(t('certLocked'))}</p>`}</section>
  ${themeCard()}</main>`;
};
function themeCard() { const th = S.settings.theme || 'auto'; return `<section class="card"><label>${esc(t('theme'))} <select id="themeSel">${['auto', 'light', 'dark'].map(x => `<option value="${x}" ${x === th ? 'selected' : ''}>${esc(t('theme' + x[0].toUpperCase() + x.slice(1)))}</option>`).join('')}</select></label></section>`; }

V.module = () => {
  const uid = session.id, mid = view.id, en = modOf(mid), { m, tr } = content(mid), mp = MP(uid, mid), tab = view.tab || 'overview';
  const st = modStatus(uid, mid), lessonsDone = mp.read.length >= en.lessons.length;
  const tabs = ['overview', 'lessons', 'tasks', 'cards', 'quiz'];
  let body = '';
  if (tab === 'overview') {
    body = `${m.subtitle ? `<p class="lead">${esc(m.subtitle)}</p>` : ''}
    ${m.meta && m.meta.audience ? `<dl class="meta"><dt>${esc(t('audience'))}</dt><dd>${esc(m.meta.audience)}</dd><dt>${esc(t('duration'))}</dt><dd>${esc(m.meta.duration)}</dd><dt>${esc(t('prereq'))}</dt><dd>${esc(m.meta.prerequisite)}</dd></dl>` : ''}
    ${m.objectives.length ? `<h3>${esc(t('objectives'))}</h3><ol>${m.objectives.map(o => `<li>${esc(o)}</li>`).join('')}</ol>` : ''}
    ${m.summary && m.summary.length ? `<h3>${esc(t('keyMessages'))}</h3><ul>${m.summary.map(o => `<li>${esc(o)}</li>`).join('')}</ul>` : ''}
    <p>${esc(t('passMark', { a: en.passMark, b: en.quiz.length }))} · ${chip(st)}</p>
    <ol class="toc">${m.lessons.map((l, i) => `<li><button class="link" data-act="lesson" data-i="${i}">${mp.read.includes(i) ? '✓ ' : ''}${esc(l.title)}</button></li>`).join('')}</ol>
    <button class="btn big" data-act="lesson" data-i="${Math.min(mp.lesson, en.lessons.length - 1)}">${esc(mp.read.length ? t('continue') : t('start'))}</button>`;
  } else if (tab === 'lessons') {
    const i = Math.max(0, Math.min(view.i == null ? mp.lesson : view.i, en.lessons.length - 1)), l = m.lessons[i];
    body = `<p class="eyebrow">${esc(t('lessonOf', { a: i + 1, b: m.lessons.length }))}</p><h2>${esc(l.title)}</h2>${audioPlayer(mid, i)}
    <article class="lesson">${renderBlocks(l.blocks)}</article>
    <div class="row nav"><button class="btn ghost" data-act="lesson" data-i="${i - 1}" ${i === 0 ? 'disabled' : ''}>${esc(t('prev'))}</button>
    ${i < m.lessons.length - 1 ? `<button class="btn" data-act="lesson" data-i="${i + 1}">${esc(t('next'))}</button>` : `<button class="btn" data-act="finishLessons">${esc(t('finishLessons'))}</button>`}</div>`;
  } else if (tab === 'tasks') {
    body = `<p class="note">${esc(t('tasksIntro'))}</p><ol class="tasks">${m.tasks.map((x, i) => `<li><span>${esc(x)}</span> ${mp.signed.includes(i) ? `<span class="chip st-passed">${esc(t('signedOff'))}</span>` : `<span class="chip">${esc(t('notSignedOff'))}</span>`}</li>`).join('') || '<li>—</li>'}</ol>`;
  } else if (tab === 'cards') {
    const ci = view.ci || 0, card = m.flash[ci], flip = !!view.flip;
    body = `<p class="muted">${esc(t('tapToFlip'))} · ${esc(t('cardOf', { a: ci + 1, b: m.flash.length }))}</p>
    <button class="flash ${flip ? 'flipped' : ''}" data-act="flip"><span>${esc(flip ? card.b : card.f)}</span></button>
    <div class="row nav"><button class="btn ghost" data-act="card" data-i="${ci - 1}" ${ci === 0 ? 'disabled' : ''}>${esc(t('prev'))}</button><button class="btn" data-act="card" data-i="${ci + 1}" ${ci >= m.flash.length - 1 ? 'disabled' : ''}>${esc(t('next'))}</button></div>`;
  } else if (tab === 'quiz') body = quizView(uid, mid, m, en, mp, lessonsDone);
  return `${header(mid + ' · ' + m.title, { back: true })}<main class="wrap"><h1 class="mtitle"><span class="code">${mid}</span> ${esc(m.title)}</h1>${trNotice(tr)}
  <nav class="tabs" role="tablist">${tabs.map(x => `<button role="tab" aria-selected="${x === tab}" class="${x === tab ? 'on' : ''}" data-act="tab" data-tab="${x}">${esc(t(x))}</button>`).join('')}</nav>
  <section class="card">${body}</section></main>`;
};
function audioPlayer(mid, i) {
  const src = AUDIO[L] && AUDIO[L][mid + '-' + i];
  if (!src) return `<p class="muted small audio-none">🔇 ${esc(t('noAudio'))}</p>`;
  return `<div class="audio"><audio id="aud" preload="none" src="${esc(src)}" controls></audio><button class="btn ghost small" data-act="audRepeat">↺ ${esc(t('repeat'))}</button></div>`;
}
function quizView(uid, mid, m, en, mp, lessonsDone) {
  const lim = S.settings.attempts | 0, used = mp.tries.length;
  const draft = en.quizDraft ? `<p class="note warn">${esc(t('draftQuiz'))}</p>` : '';
  const hist = mp.tries.length ? `<p class="muted small">${esc(t('best'))}: ${mp.best}/${en.quiz.length} · ${esc(t('attempts'))}: ${used}${lim ? '/' + lim : ''}</p>` : '';
  if (!lessonsDone) return `${draft}<p class="note">${esc(t('readFirst'))}</p>${hist}`;
  if (view.result) {
    const r = view.result;
    return `<h2>${esc(t('score', { a: r.score, b: en.quiz.length }))}</h2><p class="${r.pass ? 'ok' : 'err'}">${esc(r.pass ? t('passed') : t('failed'))}</p>
    <ol class="review">${en.quiz.map((q, k) => { const tq = m.quiz[k], ok = r.ans[k] === q.a; return `<li class="${ok ? 'good' : 'bad'}"><strong>${esc(tq.q)}</strong><br>${ok ? '✓ ' : '✗ ' + esc(t('yourAnswer', { x: tq.o[r.ans[k]] })) + '<br>'}${esc(t('correctAnswer', { x: tq.o[q.a] }))}</li>`; }).join('')}</ol>
    ${!r.pass && (!lim || used < lim) ? `<button class="btn" data-act="retry">${esc(t('retry'))}</button>` : ''}${!r.pass && lim && used >= lim ? `<p class="err">${esc(t('noAttempts'))}</p>` : ''}`;
  }
  if (mp.passedAt) return `${draft}<p class="ok">${esc(t('passed'))} — ${esc(fmtDay(mp.passedAt))}</p>${hist}<button class="btn ghost" data-act="retryPassed">${esc(t('retry'))}</button>`;
  if (lim && used >= lim) return `<p class="err">${esc(t('noAttempts'))}</p>${hist}`;
  return `${draft}${hist}${lim ? `<p class="muted small">${esc(t('attemptsLeft', { n: lim - used }))}</p>` : ''}<form id="fQuiz" class="quiz">
  ${m.quiz.map((q, k) => `<fieldset><legend><span class="muted small">${esc(t('question', { a: k + 1, b: m.quiz.length }))}</span><br>${esc(q.q)}</legend>
   ${q.o.map((o, j) => `<label class="opt"><input type="radio" name="q${k}" value="${j}"><span><b>${'ABCD'[j]}</b> ${esc(o)}</span></label>`).join('')}</fieldset>`).join('')}
  <p class="err" id="err" role="alert"></p><button class="btn big">${esc(t('submit'))}</button></form>`;
}

V.cert = () => {
  const uid = view.uid || session.id, u = S.users[uid];
  if (!allPassed(uid)) return `${header(t('certificate'), { back: true })}<main class="wrap"><p class="note">${esc(t('certLocked'))}</p></main>`;
  return `${header(t('certificate'), { back: true })}<main class="wrap"><div class="row noprint"><button class="btn" data-act="print">${esc(t('print'))}</button></div>
  <div class="cert printable"><p class="eyebrow">${esc(t('company'))}</p><h1>${esc(t('certTitle'))}</h1><p>${esc(t('certBody'))}</p>
  <p class="cname">${esc(u.name)}</p><p>${esc(t('userId'))}: <strong>${esc(uid)}</strong></p><p>${esc(t('certBody2', { n: MODS.length }))}</p>
  <p class="small">${MODS.map(m => esc(m.id)).join(' · ')}</p>
  <div class="certfoot"><div><span class="muted small">${esc(t('completedOn'))}</span><br><strong>${esc(fmtDay(completedAt(uid)))}</strong></div>
  <div><span class="muted small">${esc(t('certId'))}</span><br><strong>${esc(certId(uid))}</strong></div>
  <div class="sig"><span class="muted small">${esc(t('adminSignature'))}</span><br><br>______________________<br>Akhtiyar Khan</div></div>
  <p class="muted small">${esc(t('certVerify'))}</p></div></main>`;
};

V.search = () => {
  const q = (view.q || '').trim().toLowerCase(), res = [];
  if (q.length >= 2) MODS.forEach(en => {
    const { m } = content(en.id);
    const hay = (mm, src) => {
      if (mm.title.toLowerCase().includes(q)) res.push({ id: en.id, tab: 'overview', label: mm.title, snip: '' });
      mm.lessons.forEach((l, i) => { const txt = l.title + ' ' + JSON.stringify(l.blocks.map(b => [b.x, b.b, b.items, b.sub, b.rows, b.name])); const k = txt.toLowerCase().indexOf(q);
        if (k >= 0) res.push({ id: en.id, tab: 'lessons', i, label: l.title, snip: txt.slice(Math.max(0, k - 40), k + 80).replace(/[\[\]"{}]|null|,(?=,)/g, ' ') }); });
      mm.quiz.forEach((qq, i) => { if ((qq.q + ' ' + qq.o.join(' ')).toLowerCase().includes(q)) res.push({ id: en.id, tab: 'cards', ci: i, label: qq.q, snip: '' }); });
    };
    hay(m); if (m !== en) { const before = res.length; hay(en); /* keep english hits too */ }
  });
  const seen = new Set(), uniq = res.filter(r => { const k = r.id + r.tab + (r.i == null ? '' : r.i) + (r.ci == null ? '' : r.ci); if (seen.has(k)) return false; seen.add(k); return true; });
  return `${header(t('search'), { back: true })}<main class="wrap"><form id="fSearch" class="row"><input id="sq" name="q" value="${esc(view.q || '')}" placeholder="${esc(t('searchHint'))}" autofocus><button class="btn">${esc(t('search'))}</button></form>
  ${q.length >= 2 ? `<p class="muted">${uniq.length ? esc(t('results', { n: uniq.length })) : esc(t('noResults'))}</p>` : ''}
  <div class="list">${uniq.slice(0, 80).map(r => `<button class="mod" data-act="hit" data-id="${r.id}" data-tab="${r.tab}" data-i="${r.i == null ? '' : r.i}" data-ci="${r.ci == null ? '' : r.ci}"><span class="code">${r.id}</span><span class="mt"><strong>${esc(r.label)}</strong><span class="muted small">${esc(r.snip)}</span></span></button>`).join('')}</div></main>`;
};

/* ---------------- admin views ---------------- */
V.admin = () => {
  const ids = staffIds(), n = ids.length;
  const active = ids.filter(id => P(id).lastAt > now() - 7 * 864e5).length, done = ids.filter(allPassed).length, od = ids.filter(isOverdue).length;
  const avgs = ids.map(avgBest).filter(x => x != null), avg = avgs.length ? Math.round(avgs.reduce((a, b) => a + b, 0) / avgs.length) : null;
  const chart = MODS.map(m => { const p = n ? Math.round(ids.filter(id => modStatus(id, m.id) === 'passed').length * 100 / n) : 0; return `<div class="cbar" title="${m.id}: ${p}%"><span style="height:${Math.max(p, 2)}%"></span><em>${m.id}</em></div>`; }).join('');
  return `${header(t('dashboard'))}<main class="wrap">
  <div class="tiles"><div class="tile"><b>${n}</b><span>${esc(t('totalStaff'))}</span></div><div class="tile"><b>${active}</b><span>${esc(t('active7'))}</span></div>
  <div class="tile"><b>${done}</b><span>${esc(t('completedAll'))}</span></div><div class="tile ${od ? 'bad' : ''}"><b>${od}</b><span>${esc(t('overdueCount'))}</span></div>
  <div class="tile"><b>${avg == null ? '—' : avg + '%'}</b><span>${esc(t('avgScore'))}</span></div></div>
  <section class="card"><h2>${esc(t('byModule'))}</h2><div class="chart" role="img" aria-label="${esc(t('byModule'))}">${chart}</div></section>
  <div class="row wrapbtns"><button class="btn" data-act="addPerson">${esc(t('addPerson'))}</button><button class="btn" data-act="importView">${esc(t('importReports'))}</button>
  <button class="btn ghost" data-act="reports">${esc(t('reports'))}</button><button class="btn ghost" data-act="excel">${esc(t('excel'))}</button>
  <button class="btn ghost" data-act="backupView">${esc(t('backup'))} / ${esc(t('restore'))}</button><button class="btn ghost" data-act="settings">${esc(t('settings'))}</button>
  <button class="btn ghost" data-act="contentStatus">${esc(t('contentStatus'))}</button></div>
  <h2>${esc(t('staff'))}</h2><div class="people">${ids.map(personCard).join('')}</div>
  <p class="note">${esc(t('offlineNote'))}</p></main>`;
};
function personCard(id) {
  const u = S.users[id], pc = passedCount(id), pct = overallPct(id), avg = avgBest(id), rem = MODS.filter(m => modStatus(id, m.id) !== 'passed').map(m => m.id);
  return `<article class="card person ${isOverdue(id) ? 'od' : ''}"><header><strong>${esc(u.name)}</strong><span class="muted">${esc(id)}</span></header>${bar(pct)}
  <p>${esc(t('modulesPassed', { a: pc, b: MODS.length }))} · ${esc(t('avgScore'))}: ${avg == null ? '—' : avg + '%'}</p>
  <p class="small muted">${esc(t('lastActivity'))}: ${esc(fmtDate(P(id).lastAt))}${u.pw ? '' : ' · ' + esc(t('noPwAdmin'))}</p>
  <p class="small">${esc(t('deadline'))}: ${u.deadline ? esc(u.deadline) : '—'}${isOverdue(id) ? ` <b class="err">${esc(t('overdue'))}</b>` : ''}</p>
  <p class="small muted">${esc(t('remaining'))}: ${rem.length ? esc(rem.join(', ')) : '✓'}</p>
  <button class="btn small" data-act="person" data-id="${esc(id)}">${esc(t('details'))}</button></article>`;
}
V.person = () => {
  const id = view.id, u = S.users[id]; if (!u) return V.admin();
  return `${header(u.name, { back: true })}<main class="wrap"><section class="card stack"><h1>${esc(u.name)} <span class="muted">${esc(id)}</span></h1>
  <p>${esc(t('overall'))}: <bdi>${overallPct(id)}%</bdi> · ${esc(t('modulesPassed', { a: passedCount(id), b: MODS.length }))} · ${esc(t('lastActivity'))}: ${esc(fmtDate(P(id).lastAt))}</p>
  <div class="row wrapbtns"><button class="btn" data-act="issuePw" data-id="${esc(id)}">${esc(t('issuePw'))}</button>
  <label class="inline">${esc(t('setDeadline'))} <input type="date" id="dl" value="${esc(u.deadline || '')}"></label><button class="btn ghost small" data-act="saveDeadline" data-id="${esc(id)}">${esc(t('save'))}</button>
  <button class="btn ghost" data-act="reportPerson" data-id="${esc(id)}">${esc(t('reportPerson'))}</button>
  ${allPassed(id) ? `<button class="btn ghost" data-act="certFor" data-id="${esc(id)}">${esc(t('certificate'))}</button>` : ''}
  <button class="btn danger" data-act="removePerson" data-id="${esc(id)}">${esc(t('remove'))}</button></div></section>
  <section class="card"><div class="tw"><table class="grid"><tr><th>${esc(t('module'))}</th><th>${esc(t('lessonsRead'))}</th><th>${esc(t('quizScore'))}</th><th>${esc(t('attempts'))}</th><th>${esc(t('passedOn'))}</th><th>${esc(t('practical'))}</th><th></th></tr>
  ${MODS.map(m => { const mp = P(id).mods[m.id] || { read: [], tries: [], best: -1, passedAt: 0, signed: [] };
    return `<tr><td><b>${m.id}</b> ${esc(m.title)}</td><td>${Math.min(mp.read.length, m.lessons.length)}/${m.lessons.length}</td><td>${mp.best >= 0 ? mp.best + '/' + m.quiz.length : '—'}</td><td>${mp.tries.length}</td><td>${esc(fmtDay(mp.passedAt))}</td>
    <td>${m.tasks.length ? `<button class="btn ghost small" data-act="signoff" data-id="${esc(id)}" data-m="${m.id}">${mp.signed.length}/${m.tasks.length}</button>` : '—'}</td>
    <td>${mp.tries.length ? `<button class="btn ghost small" data-act="resetQuiz" data-id="${esc(id)}" data-m="${m.id}">${esc(t('resetQuiz'))}</button>` : ''}</td></tr>`; }).join('')}</table></div></section></main>`;
};
V.signoff = () => {
  const id = view.id, m = modOf(view.m), mp = MP(id, m.id);
  return `${header(m.id + ' · ' + t('practical'), { back: true })}<main class="wrap"><section class="card"><h2>${esc(S.users[id].name)} — ${esc(m.title)}</h2><p class="muted">${esc(t('tasksIntro'))}</p>
  <form id="fSign" class="stack">${m.tasks.map((x, i) => `<label class="opt"><input type="checkbox" name="s" value="${i}" ${mp.signed.includes(i) ? 'checked' : ''}><span>${esc(x)}</span></label>`).join('')}
  <button class="btn">${esc(t('save'))}</button></form></section></main>`;
};
V.addPerson = () => `${header(t('addPerson'), { back: true })}<main class="wrap narrow"><form id="fAdd" class="card stack"><label>${esc(t('userId'))}<input name="id" required autocapitalize="characters" placeholder="MECRC000"></label>
  <label>${esc(t('name'))}<input name="name" required></label><p class="err" id="err"></p><button class="btn big">${esc(t('add'))}</button></form></main>`;
V.importView = () => `${header(t('importReports'), { back: true })}<main class="wrap narrow"><section class="card stack"><p>${esc(t('importText'))}</p>
  <input type="file" id="impFiles" multiple accept=".json,.txt,.wbr,application/json,text/plain">
  <textarea id="impText" rows="6" placeholder="${esc(t('pasteHere'))}"></textarea><button class="btn big" data-act="doImport">${esc(t('import'))}</button>
  <div id="impOut" class="stack"></div></section></main>`;
V.backupView = () => `${header(t('backup') + ' / ' + t('restore'), { back: true })}<main class="wrap narrow">
  <section class="card stack"><h2>${esc(t('backup'))}</h2><p class="muted">${esc(t('backupText'))}</p><div class="row"><button class="btn" data-act="backupFile">${esc(t('saveFile'))}</button><button class="btn ghost" data-act="backupCopy">${esc(t('copyText'))}</button></div></section>
  <section class="card stack"><h2>${esc(t('restore'))}</h2><p class="err">${esc(t('restoreText'))}</p><input type="file" id="resFile" accept=".json,.txt,.wbb,application/json,text/plain">
  <textarea id="resText" rows="5" placeholder="${esc(t('pasteHere'))}"></textarea><button class="btn danger" data-act="doRestore">${esc(t('restore'))}</button></section></main>`;
V.settings = () => `${header(t('settings'), { back: true })}<main class="wrap narrow"><form id="fSettings" class="card stack">
  <label>${esc(t('attemptLimit'))}<input type="number" min="0" max="20" name="att" value="${S.settings.attempts | 0}"></label><button class="btn">${esc(t('save'))}</button></form>
  <form id="fAdminPw" class="card stack"><h2>${esc(t('changeAdminPw'))}</h2><label>${esc(t('currentPassword'))}<input type="password" name="p0" required></label>
  <label>${esc(t('newPassword'))}<input type="password" name="p1" required></label><label>${esc(t('confirmPassword'))}<input type="password" name="p2" required></label>
  <p class="err" id="err"></p><button class="btn">${esc(t('save'))}</button></form>${themeCard()}</main>`;
V.contentStatus = () => {
  const langs = LANGS.slice(1);
  return `${header(t('contentStatus'), { back: true })}<main class="wrap"><section class="card"><h2>${esc(t('translation'))}</h2><div class="tw"><table class="grid"><tr><th>${esc(t('module'))}</th>${langs.map(([c, n]) => `<th>${esc(n)}</th>`).join('')}</tr>
  ${MODS.map(m => `<tr><td><b>${m.id}</b></td>${langs.map(([c]) => `<td>${PACKS[c] && PACKS[c][m.id] ? '✓' : '—'}</td>`).join('')}</tr>`).join('')}</table></div></section>
  <section class="card"><h2>${esc(t('audioFiles'))}</h2><div class="tw"><table class="grid"><tr><th>${esc(t('module'))}</th>${LANGS.map(([c, n]) => `<th>${esc(n)}</th>`).join('')}</tr>
  ${MODS.map(m => `<tr><td><b>${m.id}</b></td>${LANGS.map(([c]) => { const have = m.lessons.filter((_, i) => AUDIO[c] && AUDIO[c][m.id + '-' + i]).length; return `<td>${have}/${m.lessons.length}</td>`; }).join('')}</tr>`).join('')}</table></div>
  <p class="muted small">audio/&lt;lang&gt;/&lt;module&gt;-&lt;lesson number from 0&gt;.mp3</p></section></main>`;
};
V.report = () => {
  const kind = view.kind, ids = view.id ? [view.id] : staffIds().filter(id => kind !== 'pending' || !allPassed(id));
  const title = kind === 'person' ? t('reportPerson') : kind === 'pending' ? t('reportPending') : t('reportAll');
  return `${header(t('reports'), { back: true })}<main class="wrap"><div class="row noprint wrapbtns"><button class="btn" data-act="print">${esc(t('print'))}</button>
  ${!view.id ? `<button class="btn ghost" data-act="report" data-kind="all">${esc(t('reportAll'))}</button><button class="btn ghost" data-act="report" data-kind="pending">${esc(t('reportPending'))}</button>` : ''}</div>
  <div class="printable report"><h1>${esc(t('app'))} — ${esc(title)}</h1><p class="muted">${esc(t('generated'))}: ${esc(fmtDate(now()))} · ${esc(t('device'))} ${esc(S.device.id)}</p>
  <table class="grid"><tr><th>${esc(t('userId'))}</th><th>${esc(t('name'))}</th><th>%</th><th>${esc(t('modulesPassed', { a: '', b: '' }).replace(/\s+/g, ' ').trim() || 'Passed')}</th><th>${esc(t('avgScore'))}</th><th>${esc(t('deadline'))}</th><th>${esc(t('lastActivity'))}</th><th>${esc(t('remaining'))}</th></tr>
  ${ids.map(id => { const u = S.users[id], a = avgBest(id); return `<tr class="${isOverdue(id) ? 'odrow' : ''}"><td>${esc(id)}</td><td>${esc(u.name)}</td><td>${overallPct(id)}</td><td>${passedCount(id)}/${MODS.length}</td><td>${a == null ? '—' : a + '%'}</td><td>${esc(u.deadline || '—')}${isOverdue(id) ? ' ' + esc(t('overdue')) : ''}</td><td>${esc(fmtDate(P(id).lastAt))}</td><td>${esc(MODS.filter(m => modStatus(id, m.id) !== 'passed').map(m => m.id).join(', ') || '—')}</td></tr>`; }).join('')}</table>
  ${view.id ? `<h2>${esc(t('module'))}</h2><table class="grid"><tr><th>${esc(t('module'))}</th><th>${esc(t('lessonsRead'))}</th><th>${esc(t('quizScore'))}</th><th>${esc(t('attempts'))}</th><th>${esc(t('passedOn'))}</th><th>${esc(t('practical'))}</th></tr>
  ${MODS.map(m => { const mp = P(view.id).mods[m.id] || { read: [], tries: [], best: -1, passedAt: 0, signed: [] }; return `<tr><td>${m.id} ${esc(m.title)}</td><td>${Math.min(mp.read.length, m.lessons.length)}/${m.lessons.length}</td><td>${mp.best >= 0 ? mp.best + '/' + m.quiz.length : '—'}</td><td>${mp.tries.length}</td><td>${esc(fmtDay(mp.passedAt))}</td><td>${mp.signed.length}/${m.tasks.length}</td></tr>`; }).join('')}</table>` : ''}
  </div></main>`;
};

/* ---------------- export / import ---------------- */
const FMT_PROGRESS = 'mecrc-wb-progress', FMT_BACKUP = 'mecrc-wb-backup', FMT_V = 1;
function wrap(kind, body) { const payload = JSON.stringify(body); return JSON.stringify({ format: kind, v: FMT_V, app: APP_VERSION, sum: sha256(kind + payload), payload }); }
function unwrap(text) {
  let o; text = String(text || '').trim();
  try { o = JSON.parse(text); } catch (e) { throw new Error('not JSON'); }
  if (!o || (o.format !== FMT_PROGRESS && o.format !== FMT_BACKUP)) throw new Error('unknown format');
  if (o.v !== FMT_V) throw new Error('unsupported version ' + o.v);
  if (typeof o.payload !== 'string' || sha256(o.format + o.payload) !== o.sum) throw new Error('checksum mismatch (file changed or damaged)');
  return { kind: o.format, body: JSON.parse(o.payload), sum: o.sum };
}
function progressExport(uid) {
  const u = S.users[uid];
  return wrap(FMT_PROGRESS, { user: { id: uid, name: u.name }, device: S.device.id, exportedAt: now(), progress: P(uid) });
}
function validProgress(p) {
  if (!p || typeof p !== 'object' || typeof p.mods !== 'object') return 'no progress';
  for (const k in p.mods) { if (!modOf(k)) return 'unknown module ' + k; const x = p.mods[k];
    if (!Array.isArray(x.read) || !Array.isArray(x.tries) || !Array.isArray(x.signed) || typeof x.best !== 'number') return 'bad record ' + k; }
  return '';
}
function mergeProgress(uid, inc) {
  const cur = P(uid);
  for (const mid in inc.mods) {
    const a = MP(uid, mid), b = inc.mods[mid];
    a.read = Array.from(new Set(a.read.concat(b.read))).filter(i => Number.isInteger(i)).sort((x, y) => x - y);
    const key = x => x.at + ':' + x.score;
    const seen = new Set(a.tries.map(key)); b.tries.forEach(x => { if (!seen.has(key(x))) { a.tries.push(x); seen.add(key(x)); } });
    a.tries.sort((x, y) => x.at - y.at);
    a.best = Math.max(a.best, b.best);
    a.passedAt = a.passedAt && b.passedAt ? Math.min(a.passedAt, b.passedAt) : (a.passedAt || b.passedAt || 0);
    a.signed = Array.from(new Set(a.signed.concat(b.signed || []))).sort((x, y) => x - y);
    a.lesson = Math.max(a.lesson || 0, b.lesson || 0);
  }
  if ((inc.lastAt || 0) > (cur.lastAt || 0)) { cur.lastAt = inc.lastAt; cur.last = inc.last; }
  cur.updated = now();
}
function importText(text) {
  const out = [];
  let r;
  try { r = unwrap(text); } catch (e) { return [t('importBad', { why: e.message })]; }
  if (r.kind !== FMT_PROGRESS) return [t('importBad', { why: 'this is a full backup; use Restore' })];
  const b = r.body, id = b && b.user && String(b.user.id || '').toUpperCase();
  if (!id || !/^[A-Z0-9_-]{2,20}$/.test(id) || id === ADMIN_ID) return [t('importBad', { why: 'bad employee ID' })];
  const why = validProgress(b.progress); if (why) return [t('importBad', { why })];
  if (S.imports[r.sum]) return [t('importDup', { name: id })];
  const key = id + '@' + b.device, prevAt = S.imports['last:' + key] || 0;
  if (b.exportedAt <= prevAt) { S.imports[r.sum] = now(); return [t('importOld', { name: id })]; }
  if (!S.users[id]) { S.users[id] = { id, name: String(b.user.name || id).slice(0, 80), role: 'staff', pw: null, mustChange: true, fails: 0, lockUntil: 0, lang: 'en', deadline: '' }; out.push(t('importNew', { name: id })); }
  mergeProgress(id, b.progress);
  S.imports[r.sum] = now(); S.imports['last:' + key] = b.exportedAt;
  logEv('import ' + id + ' from ' + b.device); save();
  out.push(t('importOk', { name: id + ' (' + S.users[id].name + ')' }));
  return out;
}
function backupText() { return wrap(FMT_BACKUP, S); }
function restoreText(text) {
  const r = unwrap(text); if (r.kind !== FMT_BACKUP) throw new Error('this is a progress report; use Import');
  const st = r.body; if (!st.users || !st.users[ADMIN_ID] || !st.progress || !st.settings) throw new Error('incomplete backup');
  for (const id in st.progress) { const w = validProgress(st.progress[id]); if (w) throw new Error(id + ': ' + w); }
  S = st; save();
}
function readFiles(input) { return Promise.all(Array.from(input.files || []).map(f => new Promise((res, rej) => { const fr = new FileReader(); fr.onload = () => res(fr.result); fr.onerror = rej; fr.readAsText(f); }))); }

/* ---------------- Excel (xlsx, store-only zip) ---------------- */
function crc32(buf) { let c, crc = 0xFFFFFFFF; for (let n = 0; n < buf.length; n++) { c = (crc ^ buf[n]) & 0xFF; for (let k = 0; k < 8; k++) c = c & 1 ? (c >>> 1) ^ 0xEDB88320 : c >>> 1; crc = (crc >>> 8) ^ c; } return (crc ^ 0xFFFFFFFF) >>> 0; }
function zip(files) {
  const enc = new TextEncoder(), parts = [], central = []; let off = 0;
  files.forEach(([name, text]) => {
    const nb = enc.encode(name), db = enc.encode(text), crc = crc32(db);
    const h = new DataView(new ArrayBuffer(30)); h.setUint32(0, 0x04034b50, true); h.setUint16(4, 20, true); h.setUint16(6, 0x0800, true); h.setUint32(14, crc, true); h.setUint32(18, db.length, true); h.setUint32(22, db.length, true); h.setUint16(26, nb.length, true);
    parts.push(new Uint8Array(h.buffer), nb, db);
    const c = new DataView(new ArrayBuffer(46)); c.setUint32(0, 0x02014b50, true); c.setUint16(4, 20, true); c.setUint16(6, 20, true); c.setUint16(8, 0x0800, true); c.setUint32(16, crc, true); c.setUint32(20, db.length, true); c.setUint32(24, db.length, true); c.setUint16(28, nb.length, true); c.setUint32(42, off, true);
    central.push(new Uint8Array(c.buffer), nb); off += 30 + nb.length + db.length;
  });
  const csize = central.reduce((a, b) => a + b.length, 0), e = new DataView(new ArrayBuffer(22));
  e.setUint32(0, 0x06054b50, true); e.setUint16(8, files.length, true); e.setUint16(10, files.length, true); e.setUint32(12, csize, true); e.setUint32(16, off, true);
  const all = parts.concat(central, [new Uint8Array(e.buffer)]), out = new Uint8Array(all.reduce((a, b) => a + b.length, 0)); let p = 0; all.forEach(x => { out.set(x, p); p += x.length; }); return out;
}
function xlsx(sheets) {
  const x = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c])).replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F]/g, '');
  const col = i => { let s = ''; i++; while (i) { const m = (i - 1) % 26; s = String.fromCharCode(65 + m) + s; i = (i - 1) / 26 | 0; } return s; };
  const sheetXml = rows => `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>${rows.map((r, ri) => `<row r="${ri + 1}">${r.map((v, ci) => typeof v === 'number' ? `<c r="${col(ci)}${ri + 1}"><v>${v}</v></c>` : `<c r="${col(ci)}${ri + 1}" t="inlineStr"${ri === 0 ? ' s="1"' : ''}><is><t xml:space="preserve">${x(v)}</t></is></c>`).join('')}</row>`).join('')}</sheetData></worksheet>`;
  const files = [
    ['[Content_Types].xml', `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>${sheets.map((s, i) => `<Override PartName="/xl/worksheets/sheet${i + 1}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>`).join('')}</Types>`],
    ['_rels/.rels', `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>`],
    ['xl/workbook.xml', `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>${sheets.map((s, i) => `<sheet name="${x(s.name)}" sheetId="${i + 1}" r:id="rId${i + 1}"/>`).join('')}</sheets></workbook>`],
    ['xl/_rels/workbook.xml.rels', `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">${sheets.map((s, i) => `<Relationship Id="rId${i + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet${i + 1}.xml"/>`).join('')}<Relationship Id="rId${sheets.length + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>`],
    ['xl/styles.xml', `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts><fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills><borders count="1"><border/></borders><cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="2"><xf/><xf fontId="1" applyFont="1"/></cellXfs></styleSheet>`],
  ].concat(sheets.map((s, i) => [`xl/worksheets/sheet${i + 1}.xml`, sheetXml(s.rows)]));
  return zip(files);
}
function excelExport() {
  const ids = staffIds();
  const sum = [['Employee ID', 'Name', 'Overall %', 'Modules passed', 'Modules total', 'Average best score %', 'Deadline', 'Overdue', 'Last activity', 'Remaining']]
    .concat(ids.map(id => { const u = S.users[id], a = avgBest(id); return [id, u.name, overallPct(id), passedCount(id), MODS.length, a == null ? '' : a, u.deadline || '', isOverdue(id) ? 'YES' : '', P(id).lastAt ? new Date(P(id).lastAt).toISOString().slice(0, 16).replace('T', ' ') : '', MODS.filter(m => modStatus(id, m.id) !== 'passed').map(m => m.id).join(' ')]; }));
  const det = [['Employee ID', 'Name', 'Module', 'Title', 'Lessons read', 'Lessons total', 'Best score', 'Questions', 'Attempts', 'Passed on', 'Practical signed', 'Practical total']];
  ids.forEach(id => MODS.forEach(m => { const mp = P(id).mods[m.id] || { read: [], tries: [], best: -1, passedAt: 0, signed: [] };
    det.push([id, S.users[id].name, m.id, m.title, Math.min(mp.read.length, m.lessons.length), m.lessons.length, mp.best >= 0 ? mp.best : '', m.quiz.length, mp.tries.length, mp.passedAt ? new Date(mp.passedAt).toISOString().slice(0, 10) : '', mp.signed.length, m.tasks.length]); }));
  dlBytes('MECRC_WashBay_Report_' + stamp() + '.xlsx', xlsx([{ name: 'Summary', rows: sum }, { name: 'By module', rows: det }]), 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet');
}
window.WB_TEST = { sha256, xlsx, unwrap, wrap, importText, progressExport, backupText, restoreText, state: () => S, mods: MODS, modStatus, setNow: null };

/* ---------------- render + events ---------------- */
function applyTheme() { const th = S.settings.theme || 'auto'; if (th === 'auto') document.documentElement.removeAttribute('data-theme'); else document.documentElement.setAttribute('data-theme', th); }
function render() {
  applyTheme();
  const fn = V[view.name] || V.login;
  document.getElementById('app').innerHTML = fn();
  document.title = t('app');
  const ls = document.getElementById('langTop'); if (ls) ls.onchange = e => { setLang(e.target.value); if (session) { S.users[session.id].lang = L; } else S.settings.lang = L; save(); render(); };
  const th = document.getElementById('themeSel'); if (th) th.onchange = e => { S.settings.theme = e.target.value; save(); render(); };
  const aud = document.getElementById('aud'); if (aud && session) {
    const k = 'aud:' + session.id + ':' + view.id + ':' + view.i + ':' + L, pos = +(sessionStorage.getItem(k) || 0);
    aud.addEventListener('loadedmetadata', () => { if (pos) aud.currentTime = pos; }, { once: true });
    aud.addEventListener('timeupdate', () => { try { sessionStorage.setItem(k, aud.currentTime); } catch (e) { } });
  }
  bindForms();
}
function bindForms() {
  const f = id => document.getElementById(id), err = m => { const e = f('err'); if (e) e.textContent = m; };
  if (f('fSetup')) f('fSetup').onsubmit = async e => { e.preventDefault(); const p1 = e.target.p1.value, p2 = e.target.p2.value;
    if (p1.length < 6) return err(t('pwShort')); if (p1 !== p2) return err(t('pwMismatch'));
    S.users[ADMIN_ID].pw = await makePw(p1); S.users[ADMIN_ID].mustChange = false; S.setupDone = now(); save(); view = { name: 'login' }; render(); };
  if (f('fLogin')) f('fLogin').onsubmit = async e => { e.preventDefault(); const id = e.target.id.value.trim().toUpperCase(), pw = e.target.pw.value, u = S.users[id];
    if (!u) return err(t('wrongLogin', { n: LOCK_FAILS }));
    if (u.lockUntil > now()) return err(t('locked', { m: Math.ceil((u.lockUntil - now()) / 60e3) }));
    if (!u.pw) return err(t('noPassword'));
    if (await checkPw(u, pw)) { u.fails = 0; u.lockUntil = 0; session = { id, role: u.role, at: now() }; flash = ''; setLang(u.lang || L); logEv('signin'); save();
      stack = []; view = u.mustChange ? { name: 'changepw' } : { name: u.role === 'admin' ? 'admin' : 'home' }; render(); return; }
    u.fails = (u.fails || 0) + 1; if (u.fails >= LOCK_FAILS) { u.lockUntil = now() + LOCK_MS; u.fails = 0; save(); return err(t('locked', { m: 15 })); }
    save(); err(t('wrongLogin', { n: LOCK_FAILS - u.fails })); };
  if (f('fChange')) f('fChange').onsubmit = async e => { e.preventDefault(); const p1 = e.target.p1.value, p2 = e.target.p2.value, u = S.users[session.id];
    if (p1.length < 6) return err(t('pwShort')); if (p1 !== p2) return err(t('pwMismatch')); if (await checkPw(u, p1)) return err(t('pwSame'));
    u.pw = await makePw(p1); u.mustChange = false; logEv('pwchange'); save(); stack = []; view = { name: u.role === 'admin' ? 'admin' : 'home' }; render(); };
  if (f('fQuiz')) f('fQuiz').onsubmit = e => { e.preventDefault(); const en = modOf(view.id), ans = en.quiz.map((_, k) => { const c = e.target.querySelector(`input[name=q${k}]:checked`); return c ? +c.value : -1; });
    if (ans.includes(-1)) return err(t('answerAll'));
    const score = ans.filter((a, k) => a === en.quiz[k].a).length, pass = score >= en.passMark, mp = MP(session.id, view.id);
    mp.tries.push({ at: now(), score, lang: L }); mp.best = Math.max(mp.best, score); if (pass && !mp.passedAt) mp.passedAt = now();
    touch(session.id); P(session.id).last = view.id; save(); view.result = { score, pass, ans }; render(); window.scrollTo(0, 0); };
  if (f('fSearch')) { f('fSearch').onsubmit = e => { e.preventDefault(); view.q = f('sq').value; render(); }; }
  if (f('fAdd')) f('fAdd').onsubmit = e => { e.preventDefault(); const id = e.target.id.value.trim().toUpperCase(), name = e.target.name.value.trim();
    if (!/^[A-Z0-9_-]{2,20}$/.test(id)) return err(t('idInvalid')); if (S.users[id]) return err(t('idTaken'));
    S.users[id] = { id, name, role: 'staff', pw: null, mustChange: true, fails: 0, lockUntil: 0, lang: 'en', deadline: '' }; logEv('add ' + id); save(); view = { name: 'person', id }; render(); };
  if (f('fSign')) f('fSign').onsubmit = e => { e.preventDefault(); const mp = MP(view.id, view.m); mp.signed = Array.from(e.target.querySelectorAll('input:checked')).map(x => +x.value); P(view.id).updated = now(); logEv('signoff ' + view.id + ' ' + view.m); save(); toast(t('saved')); back(); };
  if (f('fSettings')) f('fSettings').onsubmit = e => { e.preventDefault(); S.settings.attempts = Math.max(0, Math.min(20, +e.target.att.value | 0)); save(); toast(t('saved')); };
  if (f('fAdminPw')) f('fAdminPw').onsubmit = async e => { e.preventDefault(); const u = S.users[ADMIN_ID];
    if (!(await checkPw(u, e.target.p0.value))) return err(t('wrongLogin', { n: '-' })); if (e.target.p1.value.length < 6) return err(t('pwShort')); if (e.target.p1.value !== e.target.p2.value) return err(t('pwMismatch'));
    u.pw = await makePw(e.target.p1.value); save(); toast(t('saved')); e.target.reset(); };
}
function admin() { return session && session.role === 'admin'; }
document.addEventListener('click', async e => {
  const b = e.target.closest('[data-act]'); if (!b || b.disabled) return;
  const a = b.dataset.act, d = b.dataset;
  const ADMIN_ACTS = ['addPerson', 'importView', 'reports', 'report', 'excel', 'backupView', 'settings', 'contentStatus', 'person', 'issuePw', 'saveDeadline', 'reportPerson', 'certFor', 'removePerson', 'signoff', 'resetQuiz', 'doImport', 'backupFile', 'backupCopy', 'doRestore'];
  if (ADMIN_ACTS.includes(a) && !admin()) { toast('Admin only'); return; }
  switch (a) {
    case 'back': back(); break;
    case 'signout': signOut(); break;
    case 'search': go('search', { q: '' }); break;
    case 'open': go('module', { id: d.id, tab: 'overview' }); P(session.id).last = d.id; save(); break;
    case 'resume': { const mp = MP(session.id, d.id); go('module', { id: d.id, tab: mp.read.length >= modOf(d.id).lessons.length ? 'quiz' : 'lessons', i: mp.lesson }); break; }
    case 'tab': view.tab = d.tab; view.result = null; view.flip = false; if (d.tab === 'lessons') view.i = MP(session.id, view.id).lesson; render(); break;
    case 'lesson': { const i = +d.i, en = modOf(view.id); if (i < 0 || i >= en.lessons.length) break; const mp = MP(session.id, view.id);
      if (view.tab === 'lessons' && view.i != null && view.i < i && !mp.read.includes(view.i)) mp.read.push(view.i);
      mp.lesson = i; touch(session.id); P(session.id).last = view.id; save(); view.tab = 'lessons'; view.i = i; render(); window.scrollTo(0, 0); break; }
    case 'finishLessons': { const mp = MP(session.id, view.id); if (!mp.read.includes(view.i)) mp.read.push(view.i);
      mp.read.sort((x, y) => x - y); touch(session.id); save(); const en = modOf(view.id);
      if (mp.read.length >= en.lessons.length) { toast(t('lessonsDone')); view.tab = 'quiz'; } else { const miss = en.lessons.findIndex((_, k) => !mp.read.includes(k)); view.i = miss; mp.lesson = miss; toast(t('readFirst')); }
      render(); window.scrollTo(0, 0); break; }
    case 'card': view.ci = +d.i; view.flip = false; render(); break;
    case 'flip': view.flip = !view.flip; render(); break;
    case 'retry': view.result = null; render(); break;
    case 'retryPassed': view.result = null; MP(session.id, view.id); { const mp = MP(session.id, view.id); const lim = S.settings.attempts | 0; if (lim && mp.tries.length >= lim) { toast(t('noAttempts')); break; } } view.retake = true; render(); break;
    case 'audRepeat': { const au = document.getElementById('aud'); if (au) { au.currentTime = 0; au.play(); } break; }
    case 'hit': go('module', { id: d.id, tab: d.tab, i: d.i === '' ? undefined : +d.i, ci: d.ci === '' ? 0 : +d.ci }); break;
    case 'cert': go('cert', { uid: session.id }); break;
    case 'certFor': go('cert', { uid: d.id }); break;
    case 'print': doPrint(); break;
    case 'exportMine': touch(session.id); save(); dl('WashBay_' + session.id + '_' + stamp() + '.wbr.json', progressExport(session.id), 'application/json'); break;
    case 'copyMine': copyText(progressExport(session.id)); break;
    case 'addPerson': go('addPerson'); break;
    case 'importView': go('importView'); break;
    case 'reports': go('report', { kind: 'all' }); break;
    case 'report': go('report', { kind: d.kind }, true); break;
    case 'reportPerson': go('report', { kind: 'person', id: d.id }); break;
    case 'excel': excelExport(); break;
    case 'backupView': go('backupView'); break;
    case 'settings': go('settings'); break;
    case 'contentStatus': go('contentStatus'); break;
    case 'person': go('person', { id: d.id }); break;
    case 'signoff': go('signoff', { id: d.id, m: d.m }); break;
    case 'issuePw': { const pw = tempPassword(), u = S.users[d.id]; u.pw = await makePw(pw); u.mustChange = true; u.fails = 0; u.lockUntil = 0; logEv('issuepw ' + d.id); save();
      alertBox(t('tempPwIs', { id: d.id, pw })); break; }
    case 'saveDeadline': { const v = document.getElementById('dl').value; S.users[d.id].deadline = v; save(); toast(t('saved')); render(); break; }
    case 'resetQuiz': { const mp = MP(d.id, d.m); mp.tries = []; logEv('resetquiz ' + d.id + ' ' + d.m); save(); render(); break; }
    case 'removePerson': if (await confirmBox(t('removeConfirm', { name: S.users[d.id].name }))) { delete S.users[d.id]; delete S.progress[d.id]; logEv('remove ' + d.id); save(); stack = []; view = { name: 'admin' }; render(); } break;
    case 'doImport': { const out = document.getElementById('impOut'), texts = await readFiles(document.getElementById('impFiles')); const pasted = document.getElementById('impText').value.trim(); if (pasted) texts.push(pasted);
      const msgs = []; texts.forEach(tx => msgs.push(...importText(tx))); out.innerHTML = msgs.map(m => `<p class="note">${esc(m)}</p>`).join('') || `<p class="err">${esc(t('importBad', { why: 'empty' }))}</p>`; break; }
    case 'backupFile': dl('WashBay_BACKUP_' + stamp() + '.wbb.json', backupText(), 'application/json'); break;
    case 'backupCopy': copyText(backupText()); break;
    case 'doRestore': { const texts = await readFiles(document.getElementById('resFile')); const tx = texts[0] || document.getElementById('resText').value; if (!tx.trim()) break;
      if (!(await confirmBox(t('restoreConfirm')))) break;
      try { restoreText(tx); session = null; stack = []; view = { name: 'login' }; flash = t('restoreOk'); render(); } catch (er) { toast(t('importBad', { why: er.message })); } break; }
  }
});
function alertBox(msg) { const dlg = document.getElementById('dlg'); dlg.querySelector('p').textContent = msg; dlg.querySelector('.cancel').hidden = true; return openDlg(dlg); }
function confirmBox(msg) { const dlg = document.getElementById('dlg'); dlg.querySelector('p').textContent = msg; dlg.querySelector('.cancel').hidden = false; return openDlg(dlg); }
function openDlg(dlg) { return new Promise(res => { dlg.querySelector('.okb').textContent = t('ok'); dlg.querySelector('.cancel').textContent = t('cancel'); dlg.hidden = false;
  dlg.querySelector('.okb').onclick = () => { dlg.hidden = true; res(true); }; dlg.querySelector('.cancel').onclick = () => { dlg.hidden = true; res(false); }; dlg.querySelector('.okb').focus(); }); }

/* retake after pass: show form again */
const _quizView = quizView;
quizView = function (uid, mid, m, en, mp, lessonsDone) { if (view.retake && !view.result && lessonsDone) { const saved = mp.passedAt; mp.passedAt = 0; const html = _quizView(uid, mid, m, en, mp, lessonsDone); mp.passedAt = saved; return html; } return _quizView(uid, mid, m, en, mp, lessonsDone); };

/* ---------------- start ---------------- */
S = load();
if (!S) { S = freshState(); save(); }
setLang(S.settings.lang || 'en');
view = { name: S.users[ADMIN_ID].pw ? 'login' : 'setup' };
render();
})();
