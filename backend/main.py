from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import json
from pathlib import Path
import requests
import time
import zipfile

try:
    from .orchestrator import route_query
    from .chat_memory import ChatMemory
    from .manus_client import create_task, get_task
    from .services.pdf_service import generate_pdf
    from .services.ppt_service import generate_ppt
    from .services.word_generator import generate_word
except ImportError:
    from orchestrator import route_query
    from chat_memory import ChatMemory
    from manus_client import create_task, get_task
    from services.pdf_service import generate_pdf
    from services.ppt_service import generate_ppt
    from services.word_generator import generate_word

app = FastAPI()
EXPORT_DIR = Path(__file__).resolve().parent / "exports"
TASK_PROMPTS = {}
TASK_EXPORT_CACHE = {}

# -------------------------
# CORS
# -------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

memory = ChatMemory()

# -------------------------
# Request Schema
# -------------------------
class ChatRequest(BaseModel):
    message: str
    session_id: str = "default"


def _build_export_path(task_id: str, suffix: str) -> str:
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    safe_task_id = "".join(ch for ch in task_id if ch.isalnum() or ch in ("-", "_")) or "report"
    return str((EXPORT_DIR / f"{safe_task_id}{suffix}").resolve())


def _sanitize_filename(name: str, fallback: str) -> str:
    cleaned = "".join(ch for ch in (name or "") if ch.isalnum() or ch in ("-", "_", ".", " "))
    cleaned = cleaned.strip().replace(" ", "_")
    return cleaned or fallback


def _extract_manus_file(raw_output, format_name: str):
    if not isinstance(raw_output, list):
        return None

    expected_extensions = {
        "ppt": (".pptx", ".ppt"),
        "pdf": (".pdf",),
        "word": (".docx", ".doc"),
    }.get(format_name, ())

    expected_mime_parts = {
        "ppt": ("presentation", "powerpoint"),
        "pdf": ("pdf",),
        "word": ("word", "document"),
    }.get(format_name, ())

    matches = []

    def add_match(file_url, file_name="", mime_type="", attachment_type="", timestamp=0, index=0):
        if not file_url:
            return

        lowered_name = (file_name or "").lower()
        lowered_mime = (mime_type or "").lower()
        lowered_type = (attachment_type or "").lower()

        is_expected_file = any(lowered_name.endswith(ext) for ext in expected_extensions)
        is_expected_mime = any(part in lowered_mime for part in expected_mime_parts)
        is_expected_slides = format_name == "ppt" and lowered_type == "slides"

        if is_expected_file or is_expected_mime or is_expected_slides:
            matches.append(
                {
                    "url": file_url,
                    "file_name": file_name,
                    "mime_type": lowered_mime,
                    "timestamp": timestamp or 0,
                    "index": index,
                }
            )

    for index, item in enumerate(raw_output):
        for content in item.get("content") or []:
            add_match(
                content.get("fileUrl") or content.get("url"),
                content.get("fileName") or content.get("filename") or "",
                content.get("mimeType") or content.get("content_type") or "",
                content.get("type") or "",
                item.get("timestamp") or 0,
                index,
            )

        assistant_message = item.get("assistant_message") or {}
        for attachment in assistant_message.get("attachments", []):
            add_match(
                attachment.get("url") or attachment.get("fileUrl"),
                attachment.get("filename") or attachment.get("fileName") or "",
                attachment.get("content_type") or attachment.get("mimeType") or "",
                attachment.get("type") or "",
                item.get("timestamp") or 0,
                index,
            )

    if not matches:
        return None

    return sorted(matches, key=lambda match: (match["timestamp"], match["index"]))[-1]


def _download_manus_export(file_info, task_id: str, default_suffix: str):
    original_name = file_info.get("file_name") or f"{task_id}{default_suffix}"
    if default_suffix == ".pptx" and not original_name.lower().endswith((".pptx", ".ppt")):
        original_name = f"{Path(original_name).stem or task_id}.pptx"

    safe_name = _sanitize_filename(original_name, f"{task_id}{default_suffix}")
    output_path = EXPORT_DIR / safe_name
    output_path.parent.mkdir(parents=True, exist_ok=True)

    response = requests.get(file_info["url"], timeout=120)
    response.raise_for_status()
    output_path.write_bytes(response.content)

    if default_suffix == ".pptx":
        try:
            with zipfile.ZipFile(output_path) as pptx_zip:
                pptx_zip.getinfo("[Content_Types].xml")
                pptx_zip.getinfo("ppt/presentation.xml")
        except (KeyError, zipfile.BadZipFile):
            output_path.unlink(missing_ok=True)
            raise requests.RequestException("Downloaded Manus file was not a valid PowerPoint .pptx file.")

    return str(output_path.resolve()), original_name


def _build_manus_ppt_prompt(structured, metadata, original_prompt=None):
    task_title = metadata.get("task_title") or structured.get("title") or "Presentation"
    report_json = json.dumps(structured, indent=2, ensure_ascii=True)
    original_instruction = original_prompt or "Create a professional presentation from this report."
    return f"""
Create a professional PowerPoint presentation as a real .pptx file.

Important requirements:
- Return a PowerPoint file attachment, not JSON.
- The output must be a downloadable .pptx presentation.
- Use a polished, presentation-ready business design.
- Organize the content into clear slides with titles, summaries, and supporting points.
- Keep the language professional and concise.
- Follow the user's original instruction exactly when it mentions slide count, structure, or layout.

Presentation title: {task_title}

Original user instruction:
{original_instruction}

Use this report content as the source material:
{report_json}
"""


def _wait_for_manus_file(task_id: str, format_name: str, timeout_seconds: int = 300):
    deadline = time.time() + timeout_seconds

    while time.time() < deadline:
        task_result = get_task(task_id)
        task = task_result.get("task", task_result)
        status = (task.get("status") or "").lower()
        raw_output = task.get("raw_output") or []

        if status == "completed":
            manus_file = _extract_manus_file(raw_output, format_name)
            if manus_file:
                return manus_file
            return None

        if status == "failed":
            return None

        time.sleep(3)

    return None


def _generate_manus_ppt_export(task_id: str, structured, metadata):
    export_task = create_task(
        _build_manus_ppt_prompt(structured, metadata, TASK_PROMPTS.get(task_id))
    )
    export_task_id = export_task.get("task_id") or export_task.get("id")

    if not export_task_id:
        return None

    manus_file = _wait_for_manus_file(export_task_id, "ppt")
    if not manus_file:
        return None

    try:
        file, file_name = _download_manus_export(manus_file, task_id, ".pptx")
        return {
            "status": "completed",
            "file": file,
            "file_name": file_name,
            "type": "ppt",
            "source": "manus_generated",
        }
    except requests.RequestException:
        return None


# -------------------------
# HEALTH CHECK
# -------------------------
@app.get("/health")
def health():
    return {"status": "ok"}


# -------------------------
# CHAT ENDPOINT
# -------------------------
@app.post("/chat")
def chat(data: ChatRequest):
    session_id = data.session_id
    user_message = data.message

    # store memory
    memory.add(session_id, "user", user_message)

    # route to orchestrator
    task = route_query(user_message)

    task_id = task.get("task_id") or task.get("id")

    if not task_id:
        return {
            "success": False,
            "error": task.get("error", "Failed to create task")
        }

    TASK_PROMPTS[task_id] = user_message

    return {
        "success": True,
        "task_id": task_id
    }


# -------------------------
# RESULT ENDPOINT
# -------------------------
@app.get("/result/{task_id}")
def result(task_id: str, format: str = "text", allow_generate: bool = False):
    if format == "ppt":
        cached_export = TASK_EXPORT_CACHE.get((task_id, "ppt"))
        if cached_export and Path(cached_export["file"]).exists():
            return cached_export

    result = get_task(task_id)

    task = result.get("task", result)
    status = (task.get("status") or "").lower()
    error = task.get("error") or result.get("error")
    progress = task.get("progress") or result.get("progress") or []
    metadata = task.get("metadata") or result.get("metadata") or {}
    raw_output = task.get("raw_output") or result.get("raw_output") or []

    output = (
        task.get("output")
        or result.get("output")
        or task.get("result")
        or result.get("result")
    )

    # -------------------------
    # Not completed yet
    # -------------------------
    if status != "completed":
        return {
            "status": status,
            "output": None,
            "error": error,
            "progress": progress,
            "metadata": metadata,
        }

    # -------------------------
    # Safe JSON parsing
    # -------------------------
    structured = {}
    if output:
        try:
            structured = json.loads(output)
        except Exception:
            structured = {"raw": output}

    # -------------------------
    # Export formats
    # -------------------------
    if format == "pdf":
        file = generate_pdf(structured, _build_export_path(task_id, ".pdf"))
        return {"status": "completed", "file": file, "type": "pdf"}

    if format == "word":
        file = generate_word(structured, _build_export_path(task_id, ".docx"))
        return {"status": "completed", "file": file, "type": "word"}

    if format == "ppt":
        manus_file = _extract_manus_file(raw_output, "ppt")
        if manus_file:
            try:
                file, file_name = _download_manus_export(manus_file, task_id, ".pptx")
                export_payload = {
                    "status": "completed",
                    "file": file,
                    "file_name": file_name,
                    "type": "ppt",
                    "source": "manus",
                }
                TASK_EXPORT_CACHE[(task_id, "ppt")] = export_payload
                return export_payload
            except requests.RequestException:
                pass

        if allow_generate:
            generated_manus_export = _generate_manus_ppt_export(task_id, structured, metadata)
            if generated_manus_export:
                TASK_EXPORT_CACHE[(task_id, "ppt")] = generated_manus_export
                return generated_manus_export

        return {
            "status": "failed",
            "error": "Manus PowerPoint export was not available for this task. Export PPT will not start a second Manus generation unless allow_generate=true is provided.",
            "type": "ppt",
            "source": "unavailable",
        }

    # default response
    return {
        "status": "completed",
        "output": structured,
        "progress": progress,
        "metadata": metadata,
    }
