"""Basic PDF report helper."""
from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def create_report(output_path: str | Path, title: str, rows: list[tuple[str, str]], limitations: list[str] | None = None) -> Path:
    target = Path(output_path); target.parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    table = Table([["Parameter", "Value"], *[list(row) for row in rows]], colWidths=[180, 310])
    table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#263445")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("GRID", (0, 0), (-1, -1), 0.4, colors.grey), ("PADDING", (0, 0), (-1, -1), 7)]))
    story = [Paragraph(title, styles["Title"]), Spacer(1, 14), table, Spacer(1, 16), Paragraph("Limitations and assumptions", styles["Heading2"])]
    for item in limitations or ["Prototype output is not design approval."]:
        story.append(Paragraph(item, styles["BodyText"]))
    SimpleDocTemplate(str(target), pagesize=A4).build(story)
    return target
