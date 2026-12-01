"""Recording script for human voice-over: one row per lesson per language (only where the lesson text exists in that language)."""
import json, glob, os, sys, csv
R = sys.argv[1]
mods = json.load(open(os.path.join(R, 'work/data/modules_en.json')))
packs = {}
for p in glob.glob(os.path.join(R, 'packs/*/*.json')):
    t = json.load(open(p)); packs.setdefault(os.path.basename(os.path.dirname(p)), {})[t['id']] = t
def speak(blocks):
    out = []
    for b in blocks:
        if b['t'] == 'p': out.append((b.get('b', '') + '. ' if b.get('b') else '') + b['x'])
        elif b['t'] in ('h', 'note'): out.append(b['x'])
        elif b['t'] == 'ul': out += b['items']
        elif b['t'] == 'num': out.append(b['n'] + '. ' + b['x'] + ('. ' + ' '.join(b['sub']) if b['sub'] else ''))
        elif b['t'] == 'table': out += ['; '.join(r) for r in b['rows'][1:]]
        elif b['t'] == 'equip': out.append(f"{b['n']}. {b['name']}. {b['often']}. {b['who']}.")
    return ' '.join(x.strip() for x in out if x.strip())
rows = 0
with open(os.path.join(R, 'docs', 'audio_recording_script.csv'), 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.writer(f); w.writerow(['language', 'module', 'lesson_no', 'file_name', 'lesson_title', 'text_to_read'])
    for lang in ['en', 'hi', 'ur', 'ar', 'si', 'bn', 'ne']:
        for m in mods:
            mm = m if lang == 'en' else packs.get(lang, {}).get(m['id'])
            if not mm: continue
            for i, l in enumerate(mm['lessons']):
                w.writerow([lang, m['id'], i + 1, f'audio/{lang}/{m["id"]}-{i}.mp3', l['title'], l['title'] + '. ' + speak(l['blocks'])]); rows += 1
print('rows', rows)
