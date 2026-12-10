"""Word and PDF from the same approved client text, with no model calls."""
from io import BytesIO
from html import escape
import re

HEADINGS={'Executive Summary','Relevant Background','Proposed Solution and Added Value',
    'Delivery Plan and Deliverables','Timeline','Required Resources','Technical Specifications','Scope and Delivery Requirements',
    'Assumptions','Excluded Scope','Revision Terms','Points to Confirm','Next Step',
    'Financial Breakdown','Total Project Price','Payment Terms','Offer Validity','Excluded Scope and Costs','Closing'}

def sections(text):
    heading=None;body=[]
    for line in text.splitlines()[1:]:
        if not line.strip():continue
        if line in HEADINGS:
            if body or heading:yield heading,body
            heading=line;body=[]
        else:body.append(line)
    if body or heading:yield heading,body

def payment_rows(heading,body):
    if heading!='Financial Breakdown' or not body:return None
    matches=[re.fullmatch(r'(.+): USD ([\d,]+\.\d{2})',line) for line in body]
    return [(m[1],m[2]) for m in matches] if all(matches) else None

def document_text(bundle,kind):
    from assistant_core.proposal import validate_bundle,financial_text
    c,d,draft=validate_bundle(bundle)
    if bundle['approval_status']!='approved':
        raise ValueError('Review and approve this proposal before exporting.')
    if kind not in {'technical','financial'}:raise ValueError('Unknown proposal document.')
    return draft.technical_text if kind=='technical' else financial_text(c,d)

def export_docx(bundle,kind):
    return _render(document_text(bundle,kind),'docx')

def export_pdf(bundle,kind):
    return _render(document_text(bundle,kind),'pdf')

def _render(text,format):
    import importlib.util,json,os,subprocess,sys,base64
    from pathlib import Path
    module='docx' if format=='docx' else 'reportlab'
    if importlib.util.find_spec(module):
        return _docx(text) if format=='docx' else _pdf(text)
    config=Path(__file__).resolve().parents[1]/'data/document-runtime.json'
    interpreter=os.environ.get('DOCUMENT_EXPORT_PYTHON')
    if not interpreter and config.exists():interpreter=json.loads(config.read_text(encoding='utf-8')).get('python')
    if not interpreter:
        raise ValueError('Document export dependencies are unavailable. Install the project requirements on the server.')
    # Trusted owner configuration only; never accept an executable or command
    # from browser input. The worker receives approved client text only.
    result=subprocess.run([interpreter,str(Path(__file__).resolve()),format],input=json.dumps({'text':text}),
        text=True,capture_output=True,timeout=45,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if result.returncode:raise ValueError('Document export could not finish. The saved proposal is unchanged.')
    return base64.b64decode(result.stdout,validate=True)

def _docx(text):
    from docx import Document
    from docx.shared import Inches,Pt,RGBColor
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    lines=text.splitlines();doc=Document()
    section=doc.sections[0];section.page_width=Inches(8.27);section.page_height=Inches(11.69)
    section.top_margin=section.bottom_margin=Inches(.8)
    section.left_margin=section.right_margin=Inches(.8)
    for name in ['Normal','Title','Heading 1','Footer']:
        style=doc.styles[name];style.font.name='Arial';style.font.color.rgb=RGBColor.from_string('172B4D')
    normal=doc.styles['Normal'];normal.font.size=Pt(11)
    normal.paragraph_format.space_after=Pt(6);normal.paragraph_format.line_spacing=1.1
    doc.styles['Title'].font.size=Pt(19)
    doc.styles['Heading 1'].font.size=Pt(13)
    doc.styles['Heading 1'].paragraph_format.keep_with_next=True
    for border in doc.styles['Title'].element.xpath('./w:pPr/w:pBdr/w:bottom'):border.set(qn('w:val'),'nil')
    doc.add_paragraph(lines[0],style='Title')
    for heading,body in sections(text):
        if heading:doc.add_heading(heading,1)
        rows=payment_rows(heading,body)
        if rows:
            table=doc.add_table(rows=1,cols=2);table.style='Light Shading Accent 1';table.autofit=False
            table.columns[0].width=Inches(4.8);table.columns[1].width=Inches(1.87)
            table.rows[0].cells[0].text='Milestone';table.rows[0].cells[1].text='Amount (USD)'
            repeat=OxmlElement('w:tblHeader');table.rows[0]._tr.get_or_add_trPr().append(repeat)
            for title,amount in rows:
                cells=table.add_row().cells;cells[0].text=title;cells[1].text=amount
            for row in table.rows:
                row.cells[1].paragraphs[0].alignment=2
        else:
            for i,line in enumerate(body):
                paragraph=doc.add_paragraph(line)
                if heading=='Timeline' and i<len(body)-1:paragraph.paragraph_format.keep_with_next=True
    footer=section.footer.paragraphs[0];footer.add_run('Page ')
    field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');footer._p.append(field)
    doc.core_properties.author='';doc.core_properties.title=lines[0]
    data=BytesIO();doc.save(data);return data.getvalue()

def _pdf(text):
    from reportlab.platypus import SimpleDocTemplate,Paragraph,Table,TableStyle,KeepTogether
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from pathlib import Path
    # Vera lacks U+2011/nonbreaking hyphen. Use a typographically equivalent
    # supported hyphen in PDF only, leaving the approved text and Word intact.
    text=text.translate({0x2011:'-',0x2010:'-'})
    import reportlab
    fonts=Path(reportlab.__file__).parent/'fonts'
    if 'ProposalVera' not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont('ProposalVera',str(fonts/'Vera.ttf')))
        pdfmetrics.registerFont(TTFont('ProposalVeraBold',str(fonts/'VeraBd.ttf')))
    styles=getSampleStyleSheet()
    for name in ['Normal','Title','Heading1']:
        styles[name].fontName='ProposalVeraBold' if name!='Normal' else 'ProposalVera'
        styles[name].textColor=colors.HexColor('#172B4D')
    styles['Normal'].fontSize=10;styles['Normal'].leading=14;styles['Normal'].spaceAfter=6
    styles['Title'].fontSize=18;styles['Title'].leading=23;styles['Title'].spaceAfter=16
    styles['Heading1'].fontSize=12;styles['Heading1'].leading=16;styles['Heading1'].spaceBefore=12;styles['Heading1'].spaceAfter=6
    styles['Heading1'].keepWithNext=True
    story=[Paragraph(escape(text.splitlines()[0]),styles['Title'])]
    for heading,body in sections(text):
        block=[Paragraph(escape(heading),styles['Heading1'])] if heading else []
        rows=payment_rows(heading,body)
        if rows:
            table=Table([[Paragraph('Milestone',styles['Normal']),Paragraph('Amount (USD)',styles['Normal'])]]+
                [[Paragraph(escape(title),styles['Normal']),Paragraph(amount,styles['Normal'])] for title,amount in rows],
                colWidths=[(A4[0]-104)*.72,(A4[0]-104)*.28],repeatRows=1,hAlign='LEFT')
            table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#E8EEF5')),
                ('GRID',(0,0),(-1,-1),.5,colors.HexColor('#D9D9D9')),
                ('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),8),
                ('RIGHTPADDING',(0,0),(-1,-1),8),('TOPPADDING',(0,0),(-1,-1),7),('BOTTOMPADDING',(0,0),(-1,-1),7)]))
            block.append(table)
        else:block.extend(Paragraph(escape(line),styles['Normal']) for line in body)
        story.extend([KeepTogether(block)] if heading=='Timeline' else block)
    data=BytesIO()
    def page(canvas,doc):
        canvas.setFont('Helvetica',8);canvas.drawRightString(A4[0]-52,30,f'Page {doc.page}')
    SimpleDocTemplate(data,pagesize=A4,leftMargin=52,rightMargin=52,topMargin=52,bottomMargin=48,
        title=text.splitlines()[0],author='').build(story,onFirstPage=page,onLaterPages=page)
    return data.getvalue()

if __name__=='__main__':
    import json,sys,base64
    payload=json.load(sys.stdin)
    output=_docx(payload['text']) if sys.argv[1]=='docx' else _pdf(payload['text'])
    sys.stdout.write(base64.b64encode(output).decode('ascii'))
