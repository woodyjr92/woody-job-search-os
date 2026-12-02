"""Real Word output and LibreOffice conversion; never publishes incomplete artifacts."""
import re, shutil, subprocess, tempfile
from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from pypdf import PdfReader

def render(profile, rows, folder):
    folder=Path(folder); folder.mkdir(parents=True,exist_ok=True)
    doc=Document(); sec=doc.sections[0]; sec.top_margin=sec.bottom_margin=Inches(.65); sec.left_margin=sec.right_margin=Inches(.75)
    style=doc.styles['Normal']; style.font.name='Arial'; style.font.size=Pt(11); style.paragraph_format.space_after=Pt(5)
    for name in ('Heading 1','Heading 2'):
        s=doc.styles[name]; s.font.name='Arial'; s.font.color.rgb=RGBColor(35,55,76); s.font.size=Pt(12); s.paragraph_format.space_before=Pt(8); s.paragraph_format.space_after=Pt(3)
    doc.add_heading(profile['name'],0); doc.add_paragraph(profile['headline']); doc.add_paragraph(profile.get('contact',''))
    doc.add_heading('Professional experience',1)
    # Preserve source chronology and exact employer/titles, rather than model-written claims.
    groups={}
    for e in rows: groups.setdefault((e['employer'],e['title'],e['dates']),[]).append(e)
    for (company,title,dates),items in sorted(groups.items(),key=lambda p:max(x.get('order',0) for x in p[1]),reverse=True):
        doc.add_heading(f'{title} | {company}',2); doc.add_paragraph(dates)
        for e in items: doc.add_paragraph(e['claim'],style='List Bullet')
    path=folder/'resume.docx'; doc.core_properties.author=profile['name']; doc.save(path)
    exe=shutil.which('libreoffice') or shutil.which('soffice')
    if not exe: raise RuntimeError('LibreOffice is required for PDF rendering')
    with tempfile.TemporaryDirectory() as tmp:
        p=subprocess.run([exe,'-env:UserInstallation='+Path(tmp).as_uri(),'--headless','--convert-to','pdf','--outdir',str(folder),str(path)],capture_output=True,text=True,timeout=60)
        if p.returncode: raise RuntimeError('PDF conversion failed: '+p.stderr[:500])
    pdf=folder/'resume.pdf'; reader=PdfReader(pdf); text=' '.join(p.extract_text() or '' for p in reader.pages)
    clean=lambda s:re.sub(r'\s+',' ',s).strip()
    if not 1<=len(reader.pages)<=2 or any(clean(e['claim']) not in clean(text) for e in rows): raise RuntimeError('Page count or text parity check failed')
    if not path.stat().st_size or not pdf.stat().st_size: raise RuntimeError('Missing output')
    return {'word':str(path),'pdf':str(pdf),'pages':len(reader.pages),'text_parity':True,'visual_review':'not automatically verified; human visual check required'}
