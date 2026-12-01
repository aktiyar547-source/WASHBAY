"""List / apply translation units for a module.
units.py list <modules_en.json> <MOD>            -> prints JSON list of unique strings
units.py apply <modules_en.json> <MOD> <lang> <units_<lang>.json> <out_pack.json>
"""
import sys, json
TEXT = {'title','subtitle','kicker','x','b','q','f','name','often','who'}
LISTS = {'items','sub','o','objectives','summary','tasks'}
SKIP = {'quizSource','source','id','track','src','t','n','a','passMark','quizDraft','kind'}
def walk(o, fn):
    if isinstance(o, dict):
        r = {}
        for k, v in o.items():
            if k in SKIP: r[k] = v
            elif k == 'flash': r[k] = v  # rebuilt from quiz
            elif k == 'meta': r[k] = {kk: fn(vv) for kk, vv in v.items()}
            elif k == 'rows': r[k] = [[fn(c) for c in row] for row in v]
            elif k in TEXT and isinstance(v, str): r[k] = fn(v)
            elif k in LISTS: r[k] = [fn(x) if isinstance(x, str) else walk(x, fn) for x in v]
            else: r[k] = walk(v, fn)
        return r
    if isinstance(o, list): return [walk(x, fn) for x in o]
    return o
mods = {m['id']: m for m in json.load(open(sys.argv[2]))}
m = mods[sys.argv[3]]
if sys.argv[1] == 'list':
    seen = []
    def col(s):
        if s.strip() and s not in seen: seen.append(s)
        return s
    walk(m, col); print(json.dumps(seen, ensure_ascii=False, indent=0))
else:
    tr = json.load(open(sys.argv[5]))
    missing = []
    def ap(s):
        if not s.strip(): return s
        if s not in tr: missing.append(s); return s
        return tr[s]
    out = walk(m, ap)
    if missing: raise SystemExit(f'{len(missing)} untranslated: {missing[:5]}')
    out['flash'] = [{'f': q['q'], 'b': q['o'][q['a']]} for q in out['quiz']]
    json.dump(out, open(sys.argv[6], 'w'), ensure_ascii=False, indent=1)
    print('wrote', sys.argv[6])
