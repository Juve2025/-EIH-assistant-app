import json
from pathlib import Path

from pptx import Presentation


def _format_value(value):
    if value is None:
        return ""
    if isinstance(value, (dict, list, tuple)):
        return json.dumps(value, indent=2, ensure_ascii=True)
    return str(value)


def generate_ppt(data, filename="report.pptx"):
    if not isinstance(data, dict):
        data = {"raw": _format_value(data)}

    output_path = Path(filename)
    if output_path.parent != Path("."):
        output_path.parent.mkdir(parents=True, exist_ok=True)

    prs = Presentation()

    # Title slide
    title_slide = prs.slides.add_slide(prs.slide_layouts[0])
    if title_slide.shapes.title is not None:
        title_slide.shapes.title.text = str(data.get("title", "EIH Report"))

    # Content slide
    content_slide = prs.slides.add_slide(prs.slide_layouts[1])
    if content_slide.shapes.title is not None:
        content_slide.shapes.title.text = "Report Summary"

    content_lines = []
    for key, value in data.items():
        if key != "title":
            label = str(key).replace("_", " ").title()
            content_lines.append(f"{label}: {_format_value(value)}")

    body_text = "\n".join(content_lines) if content_lines else "No report content available."

    content_placeholder = (
        content_slide.placeholders[1] if len(content_slide.placeholders) > 1 else None
    )
    if content_placeholder is not None:
        content_placeholder.text = body_text

    prs.save(str(output_path))
    return str(output_path)
