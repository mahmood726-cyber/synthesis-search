"""Build manuscript.docx from manuscript.md (tables captioned in text, numbered figures with legends).
python build_docx.py   (run from anywhere)"""
import re
from pathlib import Path

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent


def add_runs(par, text):
    for piece in re.split(r"(\*\*.+?\*\*|`.+?`|\*Alt text:\*)", text):
        if not piece:
            continue
        if piece.startswith("**"):
            par.add_run(piece[2:-2]).bold = True
        elif piece.startswith("`"):
            par.add_run(piece[1:-1]).font.name = "Consolas"
        elif piece == "*Alt text:*":
            par.add_run("Alt text:").italic = True
        else:
            par.add_run(piece)


def docx(md):
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name, st.font.size = "Calibri", Pt(11)
    for s in ("Title", "Heading 1", "Heading 2"):
        doc.styles[s].font.color.rgb = RGBColor(0, 0, 0)
    doc.styles["Title"].font.size = Pt(18)
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Inches(8.27), Inches(11.69)
    sec.left_margin = sec.right_margin = sec.top_margin = sec.bottom_margin = Inches(1)
    lines, i = md.split("\n"), 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if line.startswith("|"):
            block = []
            while i < len(lines) and lines[i].startswith("|"):
                block.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            block = [block[0]] + block[2:]
            t = doc.add_table(rows=len(block), cols=len(block[0]))
            t.style = "Table Grid"
            for r, row in enumerate(block):
                for c, text in enumerate(row):
                    par = t.cell(r, c).paragraphs[0]
                    add_runs(par, text)
                    for run in par.runs:
                        run.font.size = Pt(8.5)
                        if r == 0:
                            run.bold = True
            header = OxmlElement("w:tblHeader")
            header.set(qn("w:val"), "true")
            t.rows[0]._tr.get_or_add_trPr().append(header)
            doc.add_paragraph()
            continue
        m = re.match(r"!\[(.*)\]\((.*)\)$", line)
        if m:
            shape = doc.add_picture(str(ROOT / m.group(2)), width=Inches(6.1))
            shape._inline.docPr.set("descr", m.group(1))
        elif line.startswith("# "):
            doc.add_heading(line[2:], 0)
        elif line.startswith("## "):
            doc.add_heading(line[3:], 1)
        elif line.startswith("### "):
            doc.add_heading(line[4:], 2)
        elif line.startswith("- "):
            add_runs(doc.add_paragraph(style="List Bullet"), line[2:])
        else:
            add_runs(doc.add_paragraph(), line)
        i += 1
    doc.core_properties.author = "Mahmood Ahmad"
    doc.core_properties.title = md.split("\n")[0][2:]
    doc.save(ROOT / "manuscript.docx")

if __name__ == "__main__":
    docx((ROOT / "manuscript.md").read_text(encoding="utf-8"))
    print("written", ROOT / "manuscript.docx")
