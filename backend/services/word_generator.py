import json
from pathlib import Path

from docx import Document


def _format_value(value):
    if value is None:
        return ""
    if isinstance(value, (dict, list, tuple)):
        return json.dumps(value, indent=2, ensure_ascii=True)
    return str(value)


def generate_word(data, filename="report.docx"):
    if not isinstance(data, dict):
        data = {"raw": _format_value(data)}

    output_path = Path(filename)
    if output_path.parent != Path("."):
        output_path.parent.mkdir(parents=True, exist_ok=True)

    doc = Document()

    doc.add_heading(str(data.get("title", "EIH Report")), 0)

    for key, value in data.items():
        if key != "title":
            doc.add_heading(str(key).replace("_", " ").title(), level=1)
            doc.add_paragraph(_format_value(value))

    doc.save(str(output_path))
    return str(output_path)
