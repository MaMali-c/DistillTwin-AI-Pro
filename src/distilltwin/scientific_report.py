"""Deterministic, paginated PDF summaries; full machine evidence remains JSON."""
import io, json, hashlib, textwrap
from xml.sax.saxutils import escape

def compact(value):
    if isinstance(value,dict):
        return {k:(f'{len(v)} records; see JSON export' if k in ('frames','hold','control_history','snapshot') and isinstance(v,(dict,list)) else compact(v)) for k,v in value.items()}
    if isinstance(value,list):
        return [compact(v) for v in value[:32]] + ([{'omitted_records':len(value)-32,'source':'Full JSON export'}] if len(value)>32 else [])
    return value

def pdf_report(job):
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Preformatted
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib import colors
    raw=json.dumps(job,sort_keys=True,ensure_ascii=True,allow_nan=False).encode()
    digest=hashlib.sha256(raw).hexdigest();stream=io.BytesIO();styles=getSampleStyleSheet()
    styles.add(ParagraphStyle(name='CodeSmall',fontName='Courier',fontSize=7,leading=9,textColor=colors.HexColor('#17263D')))
    doc=SimpleDocTemplate(stream,title='DistillTwin scientific evidence',author='DistillTwin',pagesize=(595,842),leftMargin=42,rightMargin=42,topMargin=42,bottomMargin=42,invariant=1)
    story=[Paragraph('DistillTwin scientific evidence report',styles['Title']),
        Paragraph('Numerical verification is not experimental validation. HYSYS comparison requires genuine, equivalent reference data. This report confers no industrial qualification.',styles['BodyText']),Spacer(1,12),
        Paragraph('Study status: '+escape(job.get('status','unknown')),styles['Heading2']),
        Paragraph('Canonical study SHA256: '+digest,styles['BodyText'])]
    sections={'configuration':job.get('configuration',{}),'study_type':job.get('kind','verification'),**job.get('result',{})}
    for name,value in sections.items():
        story.append(Paragraph(escape(name.replace('_',' ').title()),styles['Heading2']))
        text=json.dumps(compact(value),indent=2,ensure_ascii=True,allow_nan=False)
        lines=[]
        for line in text.splitlines(): lines.extend(textwrap.wrap(line,100,replace_whitespace=False,drop_whitespace=False) or [''])
        # Small flowables prevent oversized unsplittable blocks and preserve all summaries.
        for i in range(0,len(lines),45):story.append(Preformatted('\n'.join(lines[i:i+45]),styles['CodeSmall']))
        story.append(Spacer(1,8))
    def footer(canvas,doc):
        canvas.saveState();canvas.setFont('Helvetica',8);canvas.drawString(42,25,'DistillTwin | Finite-domain evidence | Full data: JSON export');canvas.drawRightString(553,25,str(doc.page));canvas.restoreState()
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    return stream.getvalue()
