"""Regenerate fictional PDF and Word examples using the included profile text."""
from pathlib import Path
from textwrap import wrap
import json
from docx import Document
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

OUT=Path(__file__).resolve().parents[1]/"samples"


def build():
    profiles=json.loads((OUT/"profiles.json").read_text(encoding="utf-8"))
    for name,(title,skills,project) in profiles.items():
        if name.endswith(".docx"):
            doc=Document()
            doc.core_properties.author="TalentLens sample data"
            doc.add_heading(title,0)
            doc.add_paragraph("Fictional demonstration resume")
            doc.add_heading("Projects",1)
            doc.add_paragraph(project)
            row=doc.add_table(rows=1,cols=2).rows[0]
            row.cells[0].text="Skills"
            row.cells[1].text=skills
            doc.save(OUT/name)
        else:
            page=canvas.Canvas(str(OUT/name),pagesize=A4,invariant=1)
            page.setTitle(title+" | Fictional resume")
            page.setFont("Helvetica-Bold",22)
            page.drawString(48,782,title)
            page.setFont("Helvetica",11)
            page.drawString(48,750,"Fictional demonstration resume")
            y=700
            for heading,txt in [("Skills",skills),("Projects",project)]:
                page.setFont("Helvetica-Bold",15)
                page.drawString(48,y,heading)
                y-=25
                page.setFont("Helvetica",10)
                for line in wrap(txt,82):
                    page.drawString(48,y,line)
                    y-=18
                y-=18
            page.save()


if __name__=="__main__":
    build()
