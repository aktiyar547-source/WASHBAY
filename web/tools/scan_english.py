"""Leftover-English scan: every translated pack string identical to English (ignoring codes/numbers/forms)."""
import json, glob, os, re, sys
R = sys.argv[1]
en = {m['id']: m for m in json.load(open(os.path.join(R, 'work/data/modules_en.json')))}
def strings(o, acc, path=''):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in ('id','track','src','t','n','a','passMark','quizDraft','quizSource','source','kind'): continue
            strings(v, acc, path + '.' + k)
    elif isinstance(o, list):
        for i, v in enumerate(o): strings(v, acc, f'{path}[{i}]')
    elif isinstance(o, str): acc.append((path, o))
OK = re.compile(r'^(F\d\d|M\d|B\d+|WI\d\d|[A-Z0-9 .,/()+%:-]*|[\d.]+ (?:Nm|°C|bar|mm))$')
bad = 0
for p in sorted(glob.glob(os.path.join(R, 'packs/*/*.json'))):
    t = json.load(open(p)); a, b = [], []
    strings(en[t['id']], a); strings(t, b)
    same = [(pa, x) for (pa, x), (_, y) in zip(a, b) if x == y and x.strip() and not OK.match(x)]
    latin = [(pa, y) for (pa, y) in b if re.search(r'[A-Za-z]{4,}', y) and not re.fullmatch(r'.*\b(PPE|DO|LLC|MECRC|IICL|USB|SDS|DAF)\b.*', y) and not OK.match(y)]
    print(os.path.relpath(p, R), 'identical-to-English:', len(same), '| long Latin words:', len(latin), [x[1][:50] for x in latin[:4]])
    bad += len(same)
print('TOTAL identical', bad)
