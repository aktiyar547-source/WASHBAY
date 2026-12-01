import sys,os
from pptx import Presentation
src,out=sys.argv[1],sys.argv[2]
p=Presentation(src)
with open(out,'w') as f:
  for i,s in enumerate(p.slides,1):
    f.write(f'=== slide {i}\n')
    for sh in s.shapes:
      if sh.has_text_frame and sh.text_frame.text.strip():
        f.write(f' [{sh.name}|{sh.left},{sh.top}] '+sh.text_frame.text.replace('\n',' | ')+'\n')
      elif sh.shape_type==13: f.write(f' [PIC {sh.name} {sh.width}x{sh.height}]\n')
      elif sh.shape_type==6:
        for g in sh.shapes:
          if g.has_text_frame and g.text_frame.text.strip(): f.write(f'  [G {g.name}] '+g.text_frame.text.replace('\n',' | ')+'\n')
    if s.has_notes_slide and s.notes_slide.notes_text_frame.text.strip(): f.write(' NOTES: '+s.notes_slide.notes_text_frame.text.replace('\n',' ')+'\n')
