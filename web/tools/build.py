"""Build dist/index.html (single self-contained file).
Usage: python3 -I build.py <root>   (root has src/, work/data/, packs/, audio/)
"""
import sys, os, json, base64, glob, re

R = sys.argv[1]
D = os.path.join(R, 'work', 'data')
mods = json.load(open(os.path.join(D, 'modules_en.json')))
LANGS = ['en', 'hi', 'ur', 'ar', 'si', 'bn', 'ne']

# images actually referenced
used = set()
def scan(o):
    if isinstance(o, dict):
        if o.get('t') in ('img', 'equip'):
            used.add(o['src'])
        for v in o.values():
            scan(v)
    elif isinstance(o, list):
        for v in o:
            scan(v)
scan(mods)
img = {}
for f in sorted(used):
    p = os.path.join(D, 'img', f)
    img[f] = 'data:image/jpeg;base64,' + base64.b64encode(open(p, 'rb').read()).decode()

# UI strings
strs = {}
en = json.load(open(os.path.join(R, 'src', 'strings_en.json')))
for l in LANGS:
    p = os.path.join(R, 'src', f'strings_{l}.json')
    if os.path.exists(p):
        s = json.load(open(p))
        missing = [k for k in en if k not in s]
        extra = [k for k in s if k not in en]
        for k in s:  # placeholders must match
            if k in en and sorted(re.findall(r'\{\w+\}', s[k])) != sorted(re.findall(r'\{\w+\}', en[k])):
                raise SystemExit(f'strings_{l}: placeholder mismatch in {k}')
        if extra:
            raise SystemExit(f'strings_{l}: unknown keys {extra}')
        if missing:
            print(f'WARNING strings_{l}: {len(missing)} keys missing, English used: {missing[:8]}')
        strs[l] = s

# translation packs: packs/<lang>/<MOD>.json must mirror the English structure
def shape(o, path=''):
    if isinstance(o, dict):
        return {k: shape(v, path + '.' + k) for k, v in o.items() if k not in TEXT_KEYS}
    if isinstance(o, list):
        return [shape(v) for v in o]
    return o
TEXT_KEYS = {'title', 'subtitle', 'kicker', 'x', 'b', 'items', 'sub', 'rows', 'q', 'o', 'f', 'objectives', 'summary', 'tasks',
             'meta', 'name', 'often', 'who', 'quizSource', 'source'}
def check_pack(enm, tm, where):
    """structure equal except text; arrays of text same length; quiz answers identical"""
    if type(enm) != type(tm):
        raise SystemExit(f'{where}: type differs')
    if isinstance(enm, dict):
        if set(enm) != set(tm):
            raise SystemExit(f'{where}: keys differ {set(enm) ^ set(tm)}')
        for k in enm:
            if k in ('a', 'n', 't', 'src', 'passMark', 'id', 'track', 'quizDraft', 'kind') and enm[k] != tm[k]:
                raise SystemExit(f'{where}.{k}: must not change ({enm[k]!r} vs {tm[k]!r})')
            check_pack(enm[k], tm[k], where + '.' + k)
    elif isinstance(enm, list):
        if len(enm) != len(tm):
            raise SystemExit(f'{where}: list length {len(enm)} vs {len(tm)}')
        for i, (a, b) in enumerate(zip(enm, tm)):
            check_pack(a, b, f'{where}[{i}]')
    elif isinstance(enm, str):
        if not isinstance(tm, str) or (enm.strip() and not tm.strip()):
            raise SystemExit(f'{where}: empty translation')
packs = {}
byid = {m['id']: m for m in mods}
for l in LANGS[1:]:
    for p in sorted(glob.glob(os.path.join(R, 'packs', l, '*.json'))):
        tm = json.load(open(p))
        mid = tm.get('id')
        if mid not in byid:
            raise SystemExit(f'{p}: unknown module')
        check_pack(byid[mid], tm, f'{l}/{mid}')
        packs.setdefault(l, {})[mid] = tm

# audio manifest
audio = {}
for p in sorted(glob.glob(os.path.join(R, 'audio', '*', '*.mp3'))):
    l = os.path.basename(os.path.dirname(p)); k = os.path.basename(p)[:-4]
    audio.setdefault(l, {})[k] = f'audio/{l}/{k}.mp3'

data = ('window.WB_MODS=' + json.dumps(mods, ensure_ascii=False, separators=(',', ':')) + ';\n'
        'window.WB_PACKS=' + json.dumps(packs, ensure_ascii=False, separators=(',', ':')) + ';\n'
        'window.WB_STR=' + json.dumps(strs, ensure_ascii=False, separators=(',', ':')) + ';\n'
        'window.WB_AUDIO=' + json.dumps(audio, separators=(',', ':')) + ';\n'
        'window.WB_IMG=' + json.dumps(img, separators=(',', ':')) + ';')
if '</script' in data.lower():
    raise SystemExit('data contains </script')
shell = open(os.path.join(R, 'src', 'shell.html')).read()
app = open(os.path.join(R, 'src', 'app.js')).read()
out = shell.replace('/*__DATA__*/', data).replace('/*__APP__*/', app)
os.makedirs(os.path.join(R, 'dist'), exist_ok=True)
open(os.path.join(R, 'dist', 'index.html'), 'w').write(out)
print('dist/index.html', len(out.encode()) // 1024, 'KB; images', len(img), '; ui langs', list(strs), '; packs',
      {l: len(v) for l, v in packs.items()}, '; audio', {l: len(v) for l, v in audio.items()})
