"""Apply MECRC decisions and authored quizzes to modules_raw.json -> modules_en.json + changes.md
Usage: python3 -I content_fix.py <data_dir>
"""
import sys, os, json, re, copy

D = sys.argv[1]
mods = json.load(open(os.path.join(D, 'modules_raw.json')))
by = {m['id']: m for m in mods}
CHANGES, FLAGS = [], []

PHOTO_RULE = ('5 photos per container. The fifth photo is the container number, photographed from inside '
              '(interior plate). No door photo is needed. Follow the photo positions in B16 Wash Bay SOP.')

def walk_text(m):
    """yield (container, key) for every editable string in a module"""
    for l in m['lessons']:
        for b in l['blocks']:
            for k in ('x', 'b'):
                if k in b:
                    yield b, k
            if 'items' in b:
                for i in range(len(b['items'])):
                    yield b['items'], i
            if 'sub' in b:
                for i in range(len(b['sub'])):
                    yield b['sub'], i
            if 'rows' in b:
                for r in b['rows']:
                    for i in range(len(r)):
                        yield r, i

def replace(mid, old, new, why):
    m = by[mid]
    hits = 0
    for c, k in walk_text(m):
        if isinstance(c[k], str) and old in c[k]:
            c[k] = c[k].replace(old, new)
            hits += 1
    if hits != 1:
        raise SystemExit(f'{mid}: expected 1 hit for {old!r}, got {hits}')
    CHANGES.append(f'| {mid} | "{old}" | "{new}" | {why} |')

def drop_containing(mid, needle, why):
    m = by[mid]
    hits = 0
    for l in m['lessons']:
        nb = []
        for b in l['blocks']:
            txt = json.dumps(b, ensure_ascii=False)
            if needle in txt and b['t'] in ('p', 'h'):
                hits += 1
                CHANGES.append(f'| {mid} | "{b.get("x","")[:120]}" | (removed) | {why} |')
                continue
            if b['t'] == 'ul':
                keep = [x for x in b['items'] if needle not in x]
                if len(keep) != len(b['items']):
                    hits += len(b['items']) - len(keep)
                    CHANGES.append(f'| {mid} | "{[x for x in b["items"] if needle in x][0][:120]}" | (removed) | {why} |')
                    b['items'] = keep
            nb.append(b)
        l['blocks'] = nb
    if hits == 0:
        raise SystemExit(f'{mid}: nothing contains {needle!r}')

# ---------- 1. 5-photo standard ----------
replace('M8', 'Minimum set: container number and doors; inside after cleaning with doors open; floor; any damage found.',
        PHOTO_RULE + ' Also photograph any damage found.', 'MECRC decision 30 Nov 2026: 5-photo standard')
q3 = by['M8']['quiz'][2]
assert q3['q'] == 'The minimum photos include:'
old = q3['o'][1]
q3['o'][1] = '5 photos; the fifth is the container number photographed from inside'
CHANGES.append(f'| M8 quiz Q3 | option B "{old}" | "{q3["o"][1]}" | 5-photo standard |')
for mid in ('B6',):
    replace(mid, 'A minimum of 4 clear, focused photos for verification.', '5 clear, focused photos for verification.', '5-photo standard')
for mid in ('B6', 'B7', 'B8', 'B9', 'B10'):
    m = by[mid]
    n = 0
    for l in m['lessons']:
        for b in l['blocks']:
            if b['t'] == 'num' and b['x'] == 'Container Number':
                b['x'] = 'Container Number (from inside, interior plate)'
                n += 1
    if n != 1:
        raise SystemExit(f'{mid}: container number item count {n}')
    CHANGES.append(f'| {mid} | photo item "Container Number" | "Container Number (from inside, interior plate)" | 5-photo standard |')
    m['lessons'][[i for i, l in enumerate(m['lessons']) if 'Photo' in l['title']][0]]['blocks'].insert(
        0, {'t': 'note', 'x': PHOTO_RULE})
    CHANGES.append(f'| {mid} | photo slide | added note: "{PHOTO_RULE}" | 5-photo standard |')
replace('B7', 'Take and upload at least 4 post-cleaning photos for verification', 'Take and upload the 5 post-cleaning photos for verification', '5-photo standard')
replace('B8', 'Take and upload at least 4 post-cleaning photos for verification', 'Take and upload the 5 post-cleaning photos for verification', '5-photo standard')
replace('B9', 'Take and upload the standard 4 photos plus the treated-area close-up', 'Take and upload the standard 5 photos plus the treated-area close-up', '5-photo standard')
replace('B10', 'Take and upload the standard 4 photos plus the T-bar/seal close-up', 'Take and upload the standard 5 photos plus the T-bar/seal close-up', '5-photo standard')
replace('B2', 'plus the 4-photo documentation standard used across every wash type.', 'plus the 5-photo documentation standard used across every wash type.', '5-photo standard')
# editor notes visible on slides
drop_containing('B7', 'Source discrepancy', 'Editor note on slide, not training content')
drop_containing('B8', 'Corrected from source', 'Editor note on slide, not training content')

FLAGS += [
    'Photo shot list: B6-B10 list 4 named shots (floor, front panel, side walls, container number) under a 5-photo rule. '
    'B16 lists Position 1 (floor, front panel, roof) and Position 2 (floor, front panel, roof, container number) = 7 shots, also under "5 photos". '
    'The exact 5 shots are not defined consistently in the source; the app states the count and the inside container number only. Management to confirm the 5 shots.',
    'Interior wash order: B5 says Roof > Side walls > Front panel > Floor. B4/B6 (IICL) say Roof > Front panel > Left wall > Right wall > Floor > Doors. Kept as in each source.',
    'M8 quiz Q3 rewritten for the 5-photo standard; the printed deck still has the old 4-shot answer.',
    'IICL Module 3 Air Blowing: the assessment has 8 questions and a sign-off checklist, but no deck was supplied; not included as a module.',
    'Quizzes for B1, B2, B5, B12-B18 were written by Claude from the deck text (the source has no quiz). Need management approval.',
    'Answer letters in M1-M9 and IICL quizzes are kept as in the source (correct answer is B for most questions). Not reordered.',
]

# B16 wash-type grid: slide layout is 4 columns (type over its interior/exterior codes); rebuilt as a table
l = by['B16']['lessons'][1]
assert l['title'].startswith('Wash Types'), l['title']
l['blocks'] = [
    {'t': 'p', 'x': 'Same four wash types apply to both interior and exterior jobs. The job card tells you which to use.'},
    {'t': 'table', 'rows': [['Wash type', 'Interior code', 'Exterior code'], ['Water Wash', 'MCO.IXXX.WW', 'MCO.EXXX.WW'],
                            ['Steam Wash', 'MCO.IXXX.SC', 'MCO.EXXX.SC'], ['Detergent Wash', 'MCO.IXXX.CC', 'MCO.EXXX.CC'],
                            ['Special Wash', 'MCO.IXXX.SPL', 'MCO.EXXX.SPL']]},
    {'t': 'p', 'x': 'Always confirm the exact wash type on the job card before starting — the same container may need one type inside and a different type outside.'}]
CHANGES.append('| B16 | wash-type grid read as a jumbled list | rebuilt as a table (type / interior code / exterior code) from the slide positions | layout fix, wording unchanged |')

# ---------- 2. authored quizzes for decks with no source quiz ----------
def Q(q, opts, a):
    return {'q': q, 'o': opts, 'a': 'ABCD'.index(a)}

AUTH = {
 'B1': [
  Q('Who shows you the ropes during your first week?', ['The inspector', 'The Washbay Lead', 'Your buddy', 'The driver'], 'C'),
  Q('Who checks job cards and signs off completed work?', ['The inspector', 'Your buddy', 'The driver', 'The store keeper'], 'A'),
  Q('You have a safety concern. Who do you ask?', ['The driver', 'Your buddy only', 'Nobody', 'Your supervisor'], 'D'),
  Q('When is PPE required on the floor?', ['Only for steam washing', 'At all times', 'Only when the supervisor is there', 'Only in the afternoon'], 'B'),
  Q('You are not sure how to do something. What is the rule?', ['Ask before you act', 'Guess and continue', 'Wait until the end of the shift', 'Copy the nearest person'], 'A'),
  Q('Can you operate equipment you have not been trained on yet?', ['Yes, if it looks easy', 'Yes, if no one is watching', 'No', 'Only at night'], 'C'),
  Q('Who runs training and standards across the whole bay?', ['The driver', 'Your buddy', 'The inspector', 'The Washbay Lead'], 'D'),
  Q('Something feels unsafe on your first day. What do you do?', ['Keep working quietly', 'Stop and tell your buddy or supervisor', 'Leave the site', 'Post it on social media'], 'B'),
 ],
 'B2': [
  Q('Which standard does this program train every washbay operator to?', ['ISO 9001', 'IICL 5 Cleaning Standard', 'IATA DGR', 'OSHA 500'], 'B'),
  Q('How many modules are in the IICL 5 Cleaning Program?', ['Six', 'Three', 'Nine', 'Twelve'], 'A'),
  Q('Which module covers the half-circle waving motion?', ['Module 6 Detergent Cleaning', 'Module 4 Water Wash', 'Module 3 Air Blowing', 'Module 1 Introduction'], 'C'),
  Q('Which module covers temperature ranges by contaminant type?', ['Module 2 General Procedures', 'Module 3 Air Blowing', 'Module 6 Detergent Cleaning', 'Module 5 Steam Cleaning'], 'D'),
  Q('What is the suggested way to deliver the modules?', ['All in one long day', 'One module per session', 'Only by email', 'Only to supervisors'], 'B'),
  Q('What does each attendee write on the attendance sheet?', ['Phone number and address', 'MECRC ID, full name and signature', 'Only first name', 'Nothing; the trainer signs'], 'B'),
  Q('Why are completed attendance sheets filed?', ['As proof of training for audits and compliance', 'For payroll', 'For the driver', 'They are not filed'], 'A'),
  Q('Which module covers dwell time and full rinse requirements?', ['Module 3 Air Blowing', 'Module 1 Introduction', 'Module 6 Detergent Cleaning', 'Module 2 General Procedures'], 'C'),
 ],
 'B5': [
  Q('You find an unknown substance in the container. What do you do?', ['Wash it with water', 'Use maximum steam', 'Stop and ask; do not guess', 'Leave it for the inspector'], 'C'),
  Q('In which direction do you work each panel?', ['Bottom to top', 'Top to bottom', 'Left to right only', 'Any direction'], 'B'),
  Q('About how much should each stroke overlap the last one?', ['Roughly a third', 'No overlap', 'Half a metre', 'Only at corners'], 'A'),
  Q('Which surface is always washed last?', ['The roof', 'The front panel', 'The side walls', 'The floor'], 'D'),
  Q('Residue is still there after rinsing. What should you check first?', ['The weather', 'The dwell time', 'The truck number', 'The paint colour'], 'B'),
  Q('The job card conflicts with the default technique. Which wins?', ['Your own habit', 'The fastest method', 'The job card', 'The driver'], 'C'),
  Q('You are not sure how dirty a container is. How do you treat it?', ['As light soiling', 'As heavier soiling', 'Skip the wash', 'Ask the driver'], 'B'),
  Q('Which of these is a common mistake to avoid?', ['Overlapping every pass', 'Rechecking before finishing', 'Slowing down at corners', 'Cutting detergent dwell time short'], 'D'),
 ],
 'B12': [
  Q('Which is the clearest way to report a problem?', ['"Something\'s off over there"', '"The hose on bay 3 is cut"', 'Say nothing', 'Tell the driver'], 'B'),
  Q('When should you raise a problem with your supervisor?', ['The same day', 'At the next shift', 'At the end of the month', 'Only if asked'], 'A'),
  Q('Which of these can get a job rejected?', ['Greeting the driver', 'Photos that match the standard', 'Wrong or missing photos', 'A clear handover'], 'C'),
  Q('What do you do before taking the photos?', ['Leave the bay', 'Call the driver', 'Start the next container', 'Walk the container once more and check every panel and the roof'], 'D'),
  Q('Something looks borderline before sign-off. What do you do?', ['Ask the inspector', 'Sign it off anyway', 'Hide it in the photos', 'Rewash the next container'], 'A'),
  Q('How do you close every interaction with a driver?', ['Walk away', 'Say thank you', 'Ask for a tip', 'Take a photo of him'], 'B'),
  Q('Which should be passed on at shift handover?', ['Your lunch plans', 'Nothing', 'Equipment that is damaged or acting up', 'Only finished jobs'], 'C'),
  Q('What do you compare your photos to before saving them?', ['Yesterday\'s photos', 'The driver\'s photos', 'Nothing', 'The standard shots'], 'D'),
 ],
 'B13': [
  Q('When do you check hoses for cuts, bulges or worn fittings?', ['At the end of the month', 'Before connecting, before the shift', 'Only after damage', 'Never'], 'B'),
  Q('What must happen before you disconnect pressure washer hoses?', ['Pressure is fully released', 'The hose is twisted', 'The nozzle is removed by force', 'Nothing'], 'A'),
  Q('How should nozzles and fittings be tightened?', ['With a hammer', 'As tight as possible with a wrench', 'Hand-tighten only', 'They are never tightened'], 'C'),
  Q('How do you coil a hose?', ['In a tight fold', 'Twisted', 'Dragged into a pile', 'In wide loops, never a tight fold'], 'D'),
  Q('Equipment is damaged. What do you do first?', ['Stop using it immediately', 'Fix it yourself', 'Hide it', 'Use it carefully until the end of shift'], 'A'),
  Q('When do you log what you used?', ['Days later', 'At the end of each shift', 'Only when asked', 'Once a month'], 'B'),
  Q('What does extra chemical mean, according to the training?', ['A cleaner container', 'A faster job', 'Not cleaner; mix to the exact ratio', 'Less rinsing'], 'C'),
  Q('When should water flow be turned off?', ['Never', 'Only at the end of the shift', 'Only when the supervisor says', 'Between containers'], 'D'),
 ],
 'B14': [
  Q('What are the 5 steps of 5S, in order?', ['Shine, Sort, Sustain, Standardize, Set in Order', 'Sort, Set in Order, Shine, Standardize, Sustain', 'Sort, Shine, Sell, Store, Sustain', 'Set, Sort, Sweep, Store, Stop'], 'B'),
  Q('What does "Sort" mean?', ['Remove anything not needed for the job in front of you', 'Clean the floor', 'Paint the walls', 'Order new tools'], 'A'),
  Q('A tool is not in its fixed place. What does that tell you?', ['Nothing', 'It was never needed', 'It is in use or missing', 'It was sold'], 'C'),
  Q('Which step is called the hardest and most important?', ['Sort', 'Shine', 'Standardize', 'Sustain'], 'D'),
  Q('When do you clean your area?', ['Only at the end of the shift', 'As you go, between jobs', 'Only before an inspection', 'Once a week'], 'B'),
  Q('Where do ladders go after use?', ['Back to their storage point right away', 'Across the lane', 'On the container roof', 'Anywhere nearby'], 'A'),
  Q('What does "Standardize" mean?', ['Each operator chooses a layout', 'Clean only on Fridays', 'Everyone keeps their area the same way', 'Buy standard tools'], 'C'),
  Q('How should you leave your area at the end of the shift?', ['As it is', 'For the next shift to clean', 'With hoses in the lane', 'Exactly as you would want to find it'], 'D'),
 ],
 'B15': [
  Q('What is the first level on the growth path?', ['Team Lead', 'New Operator', 'Senior Operator', 'Qualified Operator'], 'B'),
  Q('Which level works independently to the full standard on every job?', ['Qualified Operator', 'New Operator', 'Team Lead', 'Visitor'], 'A'),
  Q('Which level is trusted with harder jobs and mentors newer teammates?', ['New Operator', 'Qualified Operator', 'Senior Operator', 'Driver'], 'C'),
  Q('What gets noticed, according to the training?', ['One good day', 'Working fast only', 'Talking a lot', 'Consistency'], 'D'),
  Q('Which of these helps unlock the next level?', ['A clean safety record over time', 'Skipping skill checks', 'Working alone always', 'Changing the method'], 'A'),
  Q('How do you find out where you stand?', ['Guess', 'Ask your supervisor', 'Ask a driver', 'Wait for a letter'], 'B'),
  Q('What can consistent high performance lead to?', ['Fewer breaks', 'Less training', 'Being asked to help train newer operators', 'Working without PPE'], 'C'),
  Q('What does the training say about speed of progress?', ['Rush to the top', 'Skip levels', 'Progress is random', 'No rush; steady progress is the goal'], 'D'),
 ],
 'B16': [
  Q('What must match the unit physically in the bay?', ['The driver\'s name', 'The container number on the job card', 'The truck colour', 'The weather'], 'B'),
  Q('Can one container have two wash types?', ['Yes, one inside and a different one outside', 'No, never', 'Only reefers', 'Only on Fridays'], 'A'),
  Q('What is the correct order before washing starts?', ['Truck moves in, then air blow', 'Begin washing, then secure doors', 'Air blow, truck moves in, doors secured, lane clear, begin washing', 'Lane clear only'], 'C'),
  Q('What is required before rooftop washing?', ['Nothing', 'A second wash', 'A photo of the driver', 'Offload the unit and wear a safety harness'], 'D'),
  Q('What is the exterior wash order?', ['Floor, roof, walls', 'Roof, front panel, right side wall, door side, left side', 'Doors first, roof last', 'Any order'], 'B'),
  Q('How many photos are required per container?', ['5', '2', '4', '10'], 'A'),
  Q('Which photo is NOT needed?', ['Floor', 'Roof', 'Door photo', 'Container number'], 'C'),
  Q('What is the last close-out step?', ['Take the photos', 'Air blow', 'Read the job card', 'Return the ladder and hose'], 'D'),
 ],
 'B17': [
  Q('What does the hi-vis vest protect you from?', ['Chemical splashes', 'Not being seen around moving vehicles', 'Falling objects', 'Noise'], 'B'),
  Q('Chemical gets in your eye. How long do you rinse?', ['15 minutes or more', '10 seconds', '1 minute', 'Do not rinse'], 'A'),
  Q('When is the harness needed?', ['Only when it is windy', 'Never', 'Whenever you work on a container rooftop', 'Only for steam wash'], 'C'),
  Q('What do you do before entering a container to work inside?', ['Close the doors', 'Turn off the lights', 'Nothing', 'Air-blow and ventilate it'], 'D'),
  Q('You feel dizzy or smell chemicals inside a container. What do you do?', ['Keep working faster', 'Stop and exit', 'Add more detergent', 'Close the doors'], 'B'),
  Q('What is a near-miss?', ['Something that could have caused injury but did not', 'A completed job', 'A late truck', 'A broken hose only'], 'A'),
  Q('Someone is seriously injured. What do you do?', ['Move them quickly', 'Carry on working', 'Do not move them; call for help and stay with them', 'Give them water and leave'], 'C'),
  Q('During an evacuation, how do you go to the assembly point?', ['Run', 'Drive', 'Wait for the job to finish', 'Walk, do not run'], 'D'),
 ],
 'B18': [
  Q('What is the main aim of "One Team, One Way"?', ['Each operator uses a personal method', 'Every operator follows the same steps', 'Fewer photos', 'Faster washing only'], 'B'),
  Q('Regular coaching and checks are:', ['Normal, not punishment', 'A punishment', 'Optional', 'Only for new staff'], 'A'),
  Q('What happens to damaged PPE?', ['It goes back into use', 'It is shared', 'It goes in the bin, not back into use', 'It is repaired with tape'], 'C'),
  Q('How often do you log what you use?', ['Once a month', 'Only when asked', 'Never', 'Every day, no exceptions'], 'D'),
  Q('Which is checked in the Photo Check?', ['The driver\'s photo', 'Whether your photos match the standard', 'Your phone', 'The weather'], 'B'),
  Q('How should hoses be managed?', ['No twisting, dragging or hard bends', 'Dragged across the ground', 'Folded tightly', 'Left in the lane'], 'A'),
  Q('You catch and report a problem early. What happens?', ['You are blamed', 'You lose pay', 'You are never blamed for it', 'Nothing is done'], 'C'),
  Q('Can you share your PPE?', ['Yes, always', 'Yes, with friends', 'Only on night shift', 'Not unless approved'], 'D'),
 ],
}
for mid, qs in AUTH.items():
    if by[mid]['quiz']:
        raise SystemExit(f'{mid} already has a quiz')
    for i, q in enumerate(qs, 1):
        q['n'] = i
    by[mid]['quiz'] = qs
    by[mid]['quizSource'] = 'Written from the deck text (draft, needs approval)'
    by[mid]['quizDraft'] = True

# ---------- 2b. balance correct-answer letters (source keys: B correct in 108 of 140 questions) ----------
moved = 0
for mi, m in enumerate(mods):
    if m.get('quizDraft'):
        continue  # authored quizzes are already balanced
    for k, q in enumerate(m['quiz']):
        target = (k + mi) % 4
        if q['a'] != target:
            o = q['o']; o[q['a']], o[target] = o[target], o[q['a']]; q['a'] = target; moved += 1
CHANGES.append(f'| all M and IICL quizzes | correct answer was B in 108 of 140 questions | answers swapped into a balanced A/B/C/D pattern ({moved} questions); wording unchanged; same order in every language | stop "always pick B" guessing |')
FLAGS[:] = [f for f in FLAGS if not f.startswith('Answer letters')]
FLAGS.append('Quiz answer letters in the app no longer match the printed decks and the IICL assessment answer key (answers were reordered to stop guessing). Paper tests should use a new key or be reordered the same way.')

# ---------- 3. titles, pass marks, flash cards ----------
B_TITLES = {
 'B1': 'Day 1 Orientation', 'B2': 'IICL 5 Training Program Index', 'B3': 'IICL 5 Module 1: Introduction and Purpose',
 'B4': 'IICL 5 Module 2: General Procedures', 'B5': 'How to Wash a Container: Technique', 'B6': 'IICL 5 Module 4: Water Wash (WW)',
 'B7': 'IICL 5 Module 5: Steam Cleaning (SC)', 'B8': 'IICL 5 Module 6: Detergent Cleaning (CC)', 'B9': 'IICL 5 Module 7: Special Cleaning (SPL)',
 'B10': 'IICL 5 Module 8: Reefer Organic Decay (SPL-R)', 'B11': 'IICL 5 Module 9: Environmental and Waste Disposal',
 'B12': 'Communication and Customer Quality', 'B13': 'Equipment and Consumables Care', 'B14': 'Housekeeping and 5S',
 'B15': 'Recognition and Growth Path', 'B16': 'Wash Bay Standard Operating Procedure', 'B17': 'Safety Deep-Dive', 'B18': 'One Team, One Way',
}
for m in mods:
    if m['track'] == 'B':
        m['subtitle'] = m['title']
        m['title'] = B_TITLES[m['id']]
    n = len(m['quiz'])
    if n < 8:
        raise SystemExit(f'{m["id"]} has only {n} questions')
    if m['track'] == 'M':
        m['passMark'] = m.pop('pass')[0]
    else:
        m['passMark'] = -(-n * 7 // 8)  # ceil(7/8 n): 8->7, 9->8
    for q in m['quiz']:
        assert len(q['o']) == 4 and 0 <= q['a'] < 4, (m['id'], q)
    m['flash'] = [{'f': q['q'], 'b': q['o'][q['a']]} for q in m['quiz']]

json.dump(mods, open(os.path.join(D, 'modules_en.json'), 'w'), ensure_ascii=False, indent=1)
with open(os.path.join(D, 'changes.md'), 'w') as f:
    f.write('# Content changes applied to the source decks\n\n| Module | Was | Now | Reason |\n|---|---|---|---|\n')
    f.write('\n'.join(CHANGES) + '\n\n# Open points for management\n\n' + '\n'.join('- ' + x for x in FLAGS) + '\n')
from collections import Counter
print('changes', len(CHANGES), 'flags', len(FLAGS))
print('answer spread authored', Counter('ABCD'[q['a']] for mid in AUTH for q in by[mid]['quiz']))
