"""Extract M1-M9 and B1-B18 decks + IICL assessment into modules.json and images/.
Usage: python3 -I extract.py <uploads_dir> <out_dir>
"""
import sys, os, re, json, hashlib, io, glob
from pptx import Presentation
from pptx.util import Emu
import docx
from docx.oxml.ns import qn
from PIL import Image

UP, OUT = sys.argv[1], sys.argv[2]
os.makedirs(os.path.join(OUT, 'img'), exist_ok=True)
IMGS = {}  # hash -> filename
LOG = []

def find(pattern):
    m = [f for f in glob.glob(os.path.join(UP, '*')) if re.search(pattern, os.path.basename(f))]
    if len(m) != 1:
        raise SystemExit(f'pattern {pattern!r} matched {len(m)} files: {m}')
    return m[0]

def save_img(shape):
    blob = shape.image.blob
    h = hashlib.sha1(blob).hexdigest()[:12]
    if h in IMGS:
        return IMGS[h]
    im = Image.open(io.BytesIO(blob))
    if im.mode in ('P', 'LA', 'RGBA'):
        bg = Image.new('RGB', im.size, (255, 255, 255))
        im2 = im.convert('RGBA')
        bg.paste(im2, mask=im2.split()[-1])
        im = bg
    else:
        im = im.convert('RGB')
    im.thumbnail((720, 720))
    name = f'{h}.jpg'
    im.save(os.path.join(OUT, 'img', name), 'JPEG', quality=60, optimize=True, progressive=True)
    IMGS[h] = name
    return name

BULLET = re.compile(r'^\s*[▪•\-–]\s*')

def text_of(sh):
    return [p.text.strip() for p in sh.text_frame.paragraphs if p.text.strip()]

def iter_shapes(shapes):
    for sh in shapes:
        if sh.shape_type == 6:  # group
            yield from iter_shapes(sh.shapes)
        else:
            yield sh

def slide_blocks(slide, skip_names=(), header_max=None, footer_min=6300000, big_img=1200000, code=None):
    """Ordered content blocks for a slide. Shape order = authoring order; geometry pairs labels with descriptions."""
    raw = []
    for sh in iter_shapes(slide.shapes):
        top = sh.top or 0
        if sh.name in skip_names or top >= footer_min or (header_max is not None and top < header_max):
            continue
        if getattr(sh, 'has_table', False) and sh.has_table:
            raw.append({'k': 'table', 'v': [[c.text.strip() for c in r.cells] for r in sh.table.rows]})
        elif sh.shape_type == 13:
            if (sh.width or 0) >= big_img:
                raw.append({'k': 'img', 'v': save_img(sh)})
        elif sh.has_text_frame:
            lines = text_of(sh)
            if not lines or (code and lines == [code]):
                continue
            raw.append({'k': 'text', 'v': lines, 'top': top, 'left': sh.left or 0})
    # pass 1: label + description pair (same column, description just below)
    items = []
    for r in raw:
        prev = items[-1] if items else None
        if (r['k'] == 'text' and prev and prev['k'] == 'text' and 'desc' not in prev and len(prev['v']) == 1
                and len(prev['v'][0]) <= 60 and not BULLET.match(prev['v'][0]) and not re.fullmatch(r'\d{1,2}', prev['v'][0])
                and abs(r['left'] - prev['left']) <= 150000 and 0 < r["top"] - prev["top"] <= 530000
                and not all(BULLET.match(l) for l in r['v'])):
            prev['desc'] = r['v']
            continue
        items.append(dict(r))
    blocks = []
    i = 0
    while i < len(items):
        it = items[i]
        k = it['k']
        if k == 'table':
            blocks.append({'t': 'table', 'rows': it['v']}); i += 1; continue
        if k == 'img':
            blocks.append({'t': 'img', 'src': it['v']}); i += 1; continue
        v = it['v']
        if len(v) == 1 and re.fullmatch(r'\d{1,2}', v[0]) and i + 1 < len(items) and items[i + 1]['k'] == 'text':
            nx = items[i + 1]
            blocks.append({'t': 'num', 'n': v[0], 'x': nx['v'][0], 'sub': nx['v'][1:] + nx.get('desc', [])})
            i += 2; continue
        if 'desc' in it:
            blocks.append({'t': 'p', 'b': v[0], 'x': ' '.join(it['desc'])}); i += 1; continue
        if all(BULLET.match(l) for l in v):
            its = [BULLET.sub('', l) for l in v]
            if blocks and blocks[-1]['t'] == 'ul':
                blocks[-1]['items'] += its
            else:
                blocks.append({'t': 'ul', 'items': its})
            i += 1; continue
        nxt_is_ul = i + 1 < len(items) and items[i + 1]['k'] == 'text' and all(BULLET.match(l) for l in items[i + 1]['v'])
        for l in v:
            if BULLET.match(l):
                if blocks and blocks[-1]['t'] == 'ul':
                    blocks[-1]['items'].append(BULLET.sub('', l))
                else:
                    blocks.append({'t': 'ul', 'items': [BULLET.sub('', l)]})
            elif len(v) == 1 and nxt_is_ul and len(l) <= 60:
                blocks.append({'t': 'h', 'x': l})
            else:
                blocks.append({'t': 'p', 'x': l})
        i += 1
    # consecutive plain single-line paragraphs in one column -> list (icon lists on slides)
    out = []
    for b in blocks:
        if b['t'] == 'p' and 'b' not in b and out and out[-1]['t'] == 'p' and 'b' not in out[-1] and len(b['x']) < 140 and len(out[-1]['x']) < 140:
            first = out.pop()
            out.append({'t': 'ul', 'items': [first['x'], b['x']], 'auto': 1})
        elif b['t'] == 'p' and 'b' not in b and out and out[-1].get('auto') and len(b['x']) < 140:
            out[-1]['items'].append(b['x'])
        else:
            out.append(b)
    return out

# ---------------- M decks ----------------
QRE = re.compile(r'^([A-D])\s{2,}(.*)$')

def parse_quiz_slide(slide, answers):
    qs = []
    shapes = [s for s in slide.shapes if s.has_text_frame and s.text_frame.text.strip() and 1000000 <= (s.top or 0) < 6300000]
    texts = [(s.name, text_of(s)) for s in shapes]
    i = 0
    while i < len(texts):
        lines = texts[i][1]
        if len(lines) == 1 and re.fullmatch(r'\d{1,2}', lines[0]) and i + 2 < len(texts):
            n = int(lines[0])
            q = ' '.join(texts[i + 1][1])
            opts_lines = texts[i + 2][1]
            opts = []
            for l in opts_lines:
                m = QRE.match(l)
                if not m:
                    raise SystemExit(f'bad option line {l!r}')
                opts.append(m.group(2).strip())
            if len(opts) != 4:
                raise SystemExit(f'Q{n} has {len(opts)} options')
            qs.append({'n': n, 'q': q, 'o': opts, 'a': 'ABCD'.index(answers[n])})
            i += 3
        else:
            i += 1
    return qs

def parse_m(path):
    p = Presentation(path)
    s1 = p.slides[0]
    t1 = {sh.name: ' '.join(text_of(sh)) for sh in s1.shapes if sh.has_text_frame}
    code = t1['TextBox 4']
    mod = {'id': code, 'track': 'M', 'title': t1['TextBox 7'], 'meta': {}, 'objectives': [], 'lessons': [],
           'tasks': [], 'quiz': [], 'summary': [], 'source': os.path.basename(path)[9:]}
    vals = [v for k, v in sorted(t1.items(), key=lambda kv: int(kv[0].split()[-1]))]
    for key in ('AUDIENCE', 'DURATION', 'PREREQUISITE'):
        if key in vals:
            mod['meta'][key.lower()] = vals[vals.index(key) + 1]
    answers = {}
    for s in p.slides:
        if s.has_notes_slide:
            for n, a in re.findall(r'Q(\d+)\s*=\s*([A-D])', s.notes_slide.notes_text_frame.text):
                answers[int(n)] = a
    pm = re.search(r'pass mark (\d+) of (\d+)', p.slides[0].notes_slide.notes_text_frame.text)
    mod['pass'] = [int(pm.group(1)), int(pm.group(2))] if pm else [7, 8]
    for idx, s in enumerate(p.slides):
        if idx == 0 or idx == len(p.slides) - 1:
            continue
        names = {sh.name: text_of(sh) for sh in s.shapes if sh.has_text_frame}
        eyebrow = ' '.join(names.get('TextBox 4', []))
        title = ' '.join(names.get('TextBox 5', []))
        if eyebrow == 'LEARNING OUTCOMES' or eyebrow == 'SUMMARY' or eyebrow == 'SIGN-OFF':
            items = [b['x'] for b in slide_blocks(s, header_max=1000000, code=code) if b['t'] == 'num']
            key = {'LEARNING OUTCOMES': 'objectives', 'SUMMARY': 'summary', 'SIGN-OFF': 'tasks'}[eyebrow]
            mod[key] = items
        elif eyebrow == 'TEST YOURSELF':
            mod['quiz'] += parse_quiz_slide(s, answers)
        elif eyebrow == 'EQUIPMENT GUIDE':
            blocks = equip_blocks(s)
            mod['lessons'].append({'title': title, 'kind': 'equip', 'blocks': blocks})
        else:
            blocks = slide_blocks(s, header_max=1000000, code=code)
            if not blocks:
                LOG.append(f'{code} slide {idx+1} ({eyebrow}/{title}) has no content')
                continue
            mod['lessons'].append({'title': title, 'blocks': blocks})
    mod['quiz'].sort(key=lambda q: q['n'])
    if [q['n'] for q in mod['quiz']] != list(range(1, len(mod['quiz']) + 1)):
        raise SystemExit(f'{code}: quiz numbering broken')
    return mod

def equip_blocks(slide):
    items, cur = [], None
    for sh in slide.shapes:
        if (sh.top or 0) < 1000000 or (sh.top or 0) >= 6300000:
            continue
        if sh.shape_type == 13:
            cur = {'t': 'equip', 'src': save_img(sh), 'n': '', 'name': '', 'often': '', 'who': ''}
            items.append(cur)
        elif sh.has_text_frame and cur is not None:
            t = ' '.join(text_of(sh))
            if not t:
                continue
            if re.fullmatch(r'\d{1,2}', t):
                cur['n'] = t
            elif t.startswith('How often:'):
                cur['often'] = t[len('How often:'):].strip()
            elif t.startswith('Who:'):
                cur['who'] = t[len('Who:'):].strip()
            else:
                cur['name'] = t
    return items

# ---------------- B decks ----------------
B_FILES = [
    (r'^\w{8}-01\.1_', 'B1'), (r'^\w{8}-01\.2_', 'B2'), (r'^\w{8}-02_IICL5', 'B3'), (r'^\w{8}-03\.1_', 'B4'),
    (r'^\w{8}-03\.2_', 'B5'), (r'^\w{8}-04_IICL5', 'B6'), (r'^\w{8}-05_IICL5', 'B7'), (r'^\w{8}-06_IICL5', 'B8'),
    (r'^\w{8}-07_IICL5', 'B9'), (r'^\w{8}-08_IICL5', 'B10'), (r'^\w{8}-09_IICL5', 'B11'), (r'^\w{8}-10_', 'B12'),
    (r'^\w{8}-11_', 'B13'), (r'^\w{8}-12_', 'B14'), (r'^\w{8}-13_', 'B15'), (r'Container_Wash_Bay_SOP', 'B16'),
    (r'Safety_Deep_Dive', 'B17'), (r'One_Team_One_Way', 'B18'),
]
# IICL assessment section heading -> B module
IICL_MAP = {'Module 1': 'B3', 'Module 2': 'B4', 'Module 3': None, 'Module 4': 'B6', 'Module 5': 'B7',
            'Module 6': 'B8', 'Module 7 ': 'B9', 'Module 7B': 'B10', 'Module 9': 'B11'}

def parse_b(path, bid):
    p = Presentation(path)
    s1 = p.slides[0]
    tx = [' '.join(text_of(sh)) for sh in iter_shapes(s1.shapes) if sh.has_text_frame and text_of(sh)]
    tx = [t for t in tx if not t.startswith('Prepared by') and not re.fullmatch(r'\d+', t)]
    title = tx[1] if len(tx) > 1 and tx[0].upper() == tx[0] else tx[0]
    mod = {'id': bid, 'track': 'B', 'title': title, 'kicker': tx[0], 'meta': {}, 'objectives': [], 'lessons': [],
           'tasks': [], 'quiz': [], 'summary': [], 'source': os.path.basename(path)[9:]}
    for idx, s in enumerate(p.slides):
        if idx == 0:
            continue
        # title = text box nearest the top within header band
        alltxt = ' '.join(' '.join(text_of(sh)) for sh in iter_shapes(s.shapes) if sh.has_text_frame)
        if 'END OF MODULE' in alltxt:
            bl = slide_blocks(s, footer_min=6300000)
            mod['summary'] += [x for b in bl if b['t'] in ('p', 'h') for x in [b['x']] if not x.startswith('END OF')]
            for b in bl:
                if b['t'] == 'ul': mod['summary'] += [x for x in b['items'] if not x.startswith('END OF')]
            continue
        heads = [sh for sh in iter_shapes(s.shapes) if sh.has_text_frame and text_of(sh) and (sh.top or 0) < 800000]
        heads.sort(key=lambda sh: (sh.top, sh.left))
        title = ' '.join(text_of(heads[0])) if heads else ''
        blocks = slide_blocks(s, skip_names={heads[0].name} if heads else set(), footer_min=6300000)
        if not title and not blocks:
            continue
        if not title:
            # photo-only or end slides
            if all(b['t'] == 'img' for b in blocks):
                title = 'Photos from the wash bay'
            else:
                hs = [b for b in blocks if b['t'] in ('h', 'p')]
                title = hs[0]['x'] if hs else 'Notes'
                blocks = [b for b in blocks if b is not hs[0]] if hs else blocks
        if title.upper().startswith('END OF') or (not blocks):
            if blocks:
                mod['summary'] += [b['x'] for b in blocks if b['t'] in ('p', 'h')]
            LOG.append(f'{bid} slide {idx+1} "{title}" kept as summary/empty ({len(blocks)} blocks)')
            continue
        mod['lessons'].append({'title': title, 'blocks': blocks})
    return mod

def parse_iicl(path):
    d = docx.Document(path)
    body = d.element.body
    out, part, cur_sec = {}, 'A', None
    for el in body.iterchildren():
        if el.tag == qn('w:p'):
            t = ''.join(x.text or '' for x in el.iter(qn('w:t'))).strip()
            if t.startswith('Part B — Practical'):
                part = 'B'
            m = re.match(r'^(Module \d+B?)\s+—\s+(.*)$', t)
            if m:
                key = m.group(1)
                cur_sec = key if key in IICL_MAP else key + ' '
                if cur_sec not in IICL_MAP:
                    cur_sec = None
        elif el.tag == qn('w:tbl') and cur_sec:
            rows = [[''.join(x.text or '' for x in c.iter(qn('w:t'))).strip() for c in r.findall(qn('w:tc'))]
                    for r in el.findall(qn('w:tr'))]
            entry = out.setdefault(cur_sec, {'quiz': [], 'tasks': []})
            if part == 'A':
                for k in range(0, len(rows), 2):
                    q = re.sub(r'^\d+\.\s*', '', rows[k][0])
                    opts, ans = [], None
                    for j, c in enumerate(rows[k + 1]):
                        if '[correct]' in c:
                            ans = j
                        opts.append(re.sub(r'^[A-D]\)\s*', '', c.replace('[correct]', '')).strip())
                    if len(opts) != 4 or ans is None:
                        raise SystemExit(f'IICL {cur_sec} Q{k//2+1} malformed: {rows[k+1]}')
                    entry['quiz'].append({'n': k // 2 + 1, 'q': q, 'o': opts, 'a': ans})
            else:
                for r in rows:
                    cells = [c for c in r if c and c not in ('☐', '✓', '□')]
                    if cells:
                        entry['tasks'].append(cells[0] if len(cells) == 1 else ' — '.join(cells))
    return out

def main():
    mods = []
    for i in range(1, 10):
        mods.append(parse_m(find(rf'-M{i}_.*\.pptx$')))
    iicl = parse_iicl(find(r'-IICL5_Assessment_and_SignOff\.docx$'))
    for pat, bid in B_FILES:
        mods.append(parse_b(find(pat + r'.*\.pptx$' if not pat.endswith('$') else pat), bid))
    byid = {m['id']: m for m in mods}
    for sec, bid in IICL_MAP.items():
        if sec not in iicl:
            LOG.append(f'IICL section {sec!r} not found in assessment')
            continue
        if bid is None:
            LOG.append(f'IICL {sec} (Air Blowing) has {len(iicl[sec]["quiz"])} questions but no deck; held back')
            json.dump(iicl[sec], open(os.path.join(OUT, 'iicl_module3_airblowing.json'), 'w'), indent=1)
            continue
        byid[bid]['quiz'] = iicl[sec]['quiz']
        byid[bid]['tasks'] = iicl[sec]['tasks']
        byid[bid]['quizSource'] = 'IICL5 Assessment & Sign-Off, ' + sec.strip()
    json.dump(mods, open(os.path.join(OUT, 'modules_raw.json'), 'w'), ensure_ascii=False, indent=1)
    open(os.path.join(OUT, 'extract_log.txt'), 'w').write('\n'.join(LOG))
    print('modules', len(mods), 'images', len(IMGS))
    for m in mods:
        print(m['id'], len(m['lessons']), 'lessons', len(m['quiz']), 'q', len(m['tasks']), 'tasks', '|', m['title'])

main()
