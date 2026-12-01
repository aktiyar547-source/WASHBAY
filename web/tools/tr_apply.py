"""Check and apply an index-aligned translation file.
Usage: python3 -I tr_apply.py <web_dir> <MOD>
Reads work/tr/<MOD>_en.json (unit list) and work/tr/<MOD>_tr.py (dict T[lang] = list aligned with the units),
checks counts, codes and numbers, writes work/tr/<MOD>_<lang>.json and packs/<lang>/<MOD>.json.
"""
import sys, os, json, re, runpy, subprocess
W, MOD = sys.argv[1], sys.argv[2]
EN = json.load(open(os.path.join(W, 'work/tr', f'{MOD}_en.json')))
T = runpy.run_path(os.path.join(W, 'work/tr', f'{MOD}_tr.py'))['T']
LANGS = ['hi', 'ur', 'ar', 'si', 'bn', 'ne']
DIG = str.maketrans('०१२३४५६७८९০১২৩৪৫৬৭৮৯٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹', '0123456789' * 4)
CODE = re.compile(r'\b(?:F\d\d|M\d|WI\d\d|DO|PPE|PAC|DAF|Nm|BL7916|Beta5|Gamma/L|SDS|LOTO)\b')
problems = []
# broken script: a dependent vowel sign right after a virama, or at the start of a word
BROKEN = re.compile('[\u094D][\u093E-\u094C]|[\u09CD][\u09BE-\u09CC]|[\u0DCA][\u0DCF-\u0DDF]|(?:^|\\s)[\u093E-\u094C\u09BE-\u09CC\u0DCF-\u0DDF]')
for lang in LANGS:
    arr = T[lang]
    if len(arr) != len(EN):
        sys.exit(f'{MOD}/{lang}: {len(arr)} units, expected {len(EN)}')
    for i, (e, x) in enumerate(zip(EN, arr)):
        if not x.strip():
            problems.append(f'{lang}[{i}] empty')
        if BROKEN.search(x):
            problems.append(f'{lang}[{i}] broken script: {x[:60]!r}')
        ne = sorted(re.findall(r'\d+(?:\.\d+)?', e)); nx = sorted(re.findall(r'\d+(?:\.\d+)?', x.translate(DIG)))
        if ne != nx:
            problems.append(f'{lang}[{i}] numbers {ne} vs {nx}: {e[:40]!r}')
        for c in set(CODE.findall(e)):
            if c not in x:
                problems.append(f'{lang}[{i}] code {c} missing: {e[:40]!r}')
if problems:
    print('\n'.join(problems)); sys.exit(f'{len(problems)} problems')
for lang in LANGS:
    p = os.path.join(W, 'work/tr', f'{MOD}_{lang}.json')
    json.dump(dict(zip(EN, T[lang])), open(p, 'w'), ensure_ascii=False, indent=0)
    os.makedirs(os.path.join(W, 'packs', lang), exist_ok=True)
    subprocess.run([sys.executable, '-I', os.path.join(W, 'tools/units.py'), 'apply', os.path.join(W, 'work/data/modules_en.json'),
                    MOD, lang, p, os.path.join(W, 'packs', lang, f'{MOD}.json')], check=True)
print(MOD, 'ok')
