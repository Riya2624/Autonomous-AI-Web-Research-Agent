from pathlib import Path
from io import BytesIO
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from docx import Document
from docx.shared import Pt

def markdown_to_plain_lines(markdown: str) -> list[str]:
    lines = []
    for line in markdown.splitlines():
        line = line.replace("**", "").replace("`", "")
        line = line.lstrip("#").strip()
        if line.startswith("- "):
            line = "• " + line[2:]
        if line:
            lines.append(line)
    return lines

def create_pdf(report: str) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=18*mm, leftMargin=18*mm)
    styles = getSampleStyleSheet()
    story = []
    for line in markdown_to_plain_lines(report):
        style = styles["Heading2"] if len(line) < 90 and line.isupper() else styles["BodyText"]
        story.extend([Paragraph(line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"), style), Spacer(1, 5)])
    doc.build(story)
    return buffer.getvalue()

def create_docx(report: str) -> bytes:
    doc = Document()
    doc.add_heading("Autonomous Research Report", 0)
    for line in report.splitlines():
        raw = line.strip()
        if not raw:
            continue
        if raw.startswith("# "):
            doc.add_heading(raw[2:], level=1)
        elif raw.startswith("## "):
            doc.add_heading(raw[3:], level=2)
        elif raw.startswith("### "):
            doc.add_heading(raw[4:], level=3)
        elif raw.startswith("- "):
            doc.add_paragraph(raw[2:], style="List Bullet")
        else:
            doc.add_paragraph(raw.replace("**", "").replace("`", ""))
    buffer = BytesIO()
    doc.save(buffer)
    return buffer.getvalue()
