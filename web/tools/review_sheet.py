"""Native-speaker review workbook: one sheet per language, English beside the machine translation.
Usage: python3 -I review_sheet.py <web_dir> <out.xlsx>"""
import sys, os, json, glob
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.worksheet.datavalidation import DataValidation
W, OUT = sys.argv[1], sys.argv[2]
NAMES = {'hi': 'Hindi', 'ur': 'Urdu', 'ar': 'Arabic', 'si': 'Sinhala', 'bn': 'Bengali', 'ne': 'Nepali'}
ORDER = ['M4', 'M5', 'M7', 'M1', 'M2', 'M3', 'M6', 'M8', 'M9']   # safety-critical first
ui_en = json.load(open(os.path.join(W, 'src/strings_en.json')))
wb = Workbook(); wb.remove(wb.active)
info = wb.create_sheet('How to review')
for r in [['MECRC Wash Bay Training: translation review'], [],
          ['1. Open the sheet for your language.'], ['2. Read the English (column D) and the translation (column E).'],
          ['3. Column F: choose OK, or FIX and write the corrected text in column G.'],
          ['4. Do not change numbers, form codes (F01-F12), PPE, DAF, PAC, Nm or °C values.'],
          ['5. Start with M4, M5 and M7 (hazardous containers, chemicals, isolation and lock-out).'],
          ['6. Return the file to the admin. Corrections are loaded back into the app.']]:
    info.append(r)
info['A1'].font = Font(bold=True, size=14); info.column_dimensions['A'].width = 100
head = Font(bold=True, color='FFFFFF'); fill = PatternFill('solid', fgColor='17325C')
total = 0
for lang, name in NAMES.items():
    ws = wb.create_sheet(name)
    ws.append(['Module', 'Item', 'Where', 'English', name + ' (machine translation)', 'OK / FIX', 'Corrected text', 'Reviewer', 'Date'])
    for c in ws[1]: c.font = head; c.fill = fill
    for mid in ORDER:
        en = json.load(open(os.path.join(W, 'work/tr', f'{mid}_en.json')))
        tr = json.load(open(os.path.join(W, 'work/tr', f'{mid}_{lang}.json')))
        for i, e in enumerate(en, 1):
            ws.append([mid, i, 'lesson / quiz', e, tr[e], '', '', '', '']); total += 1
    ui = json.load(open(os.path.join(W, 'src', f'strings_{lang}.json')))
    for k, v in ui.items():
        ws.append(['App screens', k, 'button / message', ui_en[k], v, '', '', '', '']); total += 1
    dv = DataValidation(type='list', formula1='"OK,FIX"', allow_blank=True); ws.add_data_validation(dv); dv.add(f'F2:F{ws.max_row}')
    for col, w in zip('ABCDEFGHI', (12, 6, 14, 60, 60, 9, 50, 14, 12)): ws.column_dimensions[col].width = w
    for row in ws.iter_rows(min_row=2):
        for c in row[3:5] + row[6:7]: c.alignment = Alignment(wrap_text=True, vertical='top')
    if lang in ('ur', 'ar'):
        for row in ws.iter_rows(min_row=1):
            row[4].alignment = Alignment(wrap_text=True, vertical='top', horizontal='right', readingOrder=2)
    ws.freeze_panes = 'D2'; ws.auto_filter.ref = f'A1:I{ws.max_row}'
wb.save(OUT); print('rows', total)
