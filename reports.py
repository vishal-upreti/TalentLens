"""PDF, Excel and CSV are generated from the same authorized and filtered rows."""
import csv
import json
from io import BytesIO, StringIO
from xml.sax.saxutils import escape

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from matcher import scoring_weights

HEADERS=("Rank","Application","Review stage","Match %","TF-IDF %","SBERT %","Skills %","Matched required skills","Requirements without a mention")
NOTE="Scores describe documented work evidence. A recruiter controls each review decision."


def weight_note(job):
    names={"lexical":"TF-IDF","semantic":"SBERT","coverage":"skills"}
    w=scoring_weights(job["mode"],json.loads(job["required_skills"]))
    return " + ".join(f"{v}% {names[k]}" for k,v in w.items() if v)


def report_rows(items):
    for item in items:
        a=item["analysis"]
        yield [item["position"],item["ref"],item["status"],item["score"],a["text_similarity"],
               a["semantic_similarity"],a["skill_coverage"],", ".join(a["matched_skills"]),", ".join(a["missing_skills"])]


def csv_report(items):
    out=StringIO(newline="")
    writer=csv.writer(out)
    writer.writerow(HEADERS)
    for row in report_rows(items):
        writer.writerow(["'"+v if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")) else v for v in row])
    return BytesIO(out.getvalue().encode("utf-8-sig"))


def xlsx_report(job,items,scope):
    book=Workbook()
    table=book.active
    table.title="Ranking"
    table.append(HEADERS)
    for row in report_rows(items):
        table.append(row)
    table.freeze_panes="C2"
    table.auto_filter.ref=table.dimensions
    for i,width in enumerate([9,16,18,13,13,13,13,48,48],1):
        table.column_dimensions[get_column_letter(i)].width=width
    for row in table.iter_rows(min_row=2):
        for cell in row[7:]:
            cell.alignment=Alignment(wrap_text=True,vertical="top")
    guide=book.create_sheet("Scoring guide")
    guide.append(["Field","Value"])
    for title,value in [("Opening",job["title"]),("Mode",job["mode"]),("Rubric","1.0"),("Filter",scope),
                        ("Weights",weight_note(job)),("Interpretation",NOTE),("Blank cells","Unavailable or inapplicable.")]:
        guide.append([title,value])
        guide.cell(guide.max_row,2).data_type="s"
    guide.column_dimensions["A"].width=22
    guide.column_dimensions["B"].width=99
    for sheet in book:
        for cell in sheet[1]:
            cell.fill=PatternFill("solid",fgColor="163E3A")
            cell.font=Font(color="FFFFFF",bold=True)
    out=BytesIO()
    book.save(out)
    out.seek(0)
    return out


def pdf_report(job,items,scope):
    out=BytesIO()
    doc=SimpleDocTemplate(out,pagesize=landscape(A4),leftMargin=30,rightMargin=30,topMargin=30,bottomMargin=34,
                          title="TalentLens recruitment review")
    styles=getSampleStyleSheet()
    body=ParagraphStyle("Cell",fontName="Helvetica",fontSize=8,leading=11)
    head=ParagraphStyle("Cell header",parent=body,textColor=colors.white,fontName="Helvetica-Bold")
    def para(val,style=body):
        return Paragraph(escape(str(val)) if val not in ("",None) else "—",style)
    story=[para("TalentLens recruitment review",styles["Heading2"]),para(job["title"],styles["Title"]),
           para(weight_note(job)),para(scope),para(NOTE),Spacer(1,12)]
    values=[[para(v,head) for v in HEADERS]]
    values.extend([[para(x) for x in row] for row in report_rows(items)])
    table=Table(values,colWidths=[36,68,72,51,52,52,48,165,205],repeatRows=1,hAlign="LEFT")
    table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#163e3a")),
        ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#edf4ef")]),
        ("VALIGN",(0,0),(-1,-1),"TOP"),("TOPPADDING",(0,0),(-1,-1),6),("BOTTOMPADDING",(0,0),(-1,-1),6)]))
    story.extend([table,Spacer(1,8),para("Tied scores share a rank. Blank components are unavailable or inapplicable.")])
    def footer(canvas,_doc):
        canvas.setFont("Helvetica",8)
        canvas.drawRightString(808,17,f"TalentLens  /  {canvas.getPageNumber()}")
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    out.seek(0)
    return out
