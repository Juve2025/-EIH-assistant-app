import json
from pathlib import Path

from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.utils import escapeOnce
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer


def _format_value(value):
    if value is None:
        return ""
    if isinstance(value, (dict, list, tuple)):
        return json.dumps(value, indent=2, ensure_ascii=True)
    return str(value)


def generate_pdf(data, filename="report.pdf"):
    if not isinstance(data, dict):
        data = {"raw": _format_value(data)}

    output_path = Path(filename)
    if output_path.parent != Path("."):
        output_path.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(str(output_path))
    styles = getSampleStyleSheet()

    content = []

    title = escapeOnce(str(data.get("title", "EIH Report")))
    content.append(Paragraph(title, styles["Title"]))
    content.append(Spacer(1, 12))

    for key, value in data.items():
        if key != "title":
            label = escapeOnce(str(key).replace("_", " ").title())
            text = escapeOnce(_format_value(value)).replace("\n", "<br/>")
            content.append(Paragraph(f"<b>{label}</b>: {text}", styles["Normal"]))
            content.append(Spacer(1, 8))

    doc.build(content)
    return str(output_path)
