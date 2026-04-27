import json
import time
from pathlib import Path
from typing import Any, Callable, Dict, Optional

import requests


DEFAULT_BACKEND_URL = "http://127.0.0.1:8000"


class BackendError(Exception):
    pass


def create_task(base_url: str, message: str, session_id: str) -> str:
    response = requests.post(
        f"{base_url.rstrip('/')}/chat",
        json={"message": message, "session_id": session_id},
        timeout=30,
    )
    response.raise_for_status()

    payload = response.json()
    if not payload.get("success"):
        raise BackendError(payload.get("error", "Failed to create task"))

    task_id = payload.get("task_id")
    if not task_id:
        raise BackendError("Backend did not return a task ID")

    return task_id


def get_result(base_url: str, task_id: str, format_name: str = "text") -> Dict[str, Any]:
    response = requests.get(
        f"{base_url.rstrip('/')}/result/{task_id}",
        params={"format": format_name},
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def wait_for_result(
    base_url: str,
    task_id: str,
    poll_interval: float = 2.0,
    timeout_seconds: int = 300,
    progress_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
) -> Dict[str, Any]:
    deadline = time.time() + timeout_seconds
    last_status = None
    last_error = None

    while time.time() < deadline:
        payload = get_result(base_url, task_id, format_name="text")
        status = (payload.get("status") or "").lower()
        last_status = status or "unknown"
        last_error = payload.get("error")

        if progress_callback is not None:
            progress_callback(payload)

        if status == "completed":
            return payload

        if status == "failed":
            raise BackendError(payload.get("error", "Task failed"))

        time.sleep(poll_interval)

    details = f"Last status: {last_status}"
    if last_error:
        details = f"{details}. Last error: {last_error}"
    raise BackendError(f"Timed out waiting for the backend result. {details}")


def format_assistant_output(payload: Dict[str, Any]) -> str:
    output = payload.get("output")
    if isinstance(output, dict):
        return _format_structured_output(output)
    if output is None:
        return "No result returned yet."
    return str(output)


def fetch_export_info(base_url: str, task_id: str, format_name: str) -> Optional[Dict[str, Any]]:
    payload = get_result(base_url, task_id, format_name=format_name)
    status = (payload.get("status") or "").lower()
    if status == "failed":
        raise BackendError(payload.get("error", f"{format_name.upper()} export failed"))
    if status != "completed":
        return None
    file_path = payload.get("file")
    if not file_path:
        return None
    return {
        "file": file_path,
        "file_name": payload.get("file_name"),
        "type": payload.get("type"),
        "source": payload.get("source"),
    }


def read_export_file(file_path: str) -> bytes:
    path = Path(file_path)
    if not path.exists():
        raise BackendError(f"Exported file not found: {file_path}")
    return path.read_bytes()


def get_download_name(file_path: str, file_name: Optional[str] = None) -> str:
    return file_name or Path(file_path).name


def get_mime_type(format_name: str) -> str:
    return {
        "pdf": "application/pdf",
        "word": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "ppt": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    }.get(format_name, "application/octet-stream")


def _format_structured_output(data: Dict[str, Any]) -> str:
    lines = []
    title = data.get("title")
    if title:
        lines.append(f"## {title}")
        lines.append("")

    for key, value in data.items():
        if key == "title":
            continue

        label = str(key).replace("_", " ").title()
        lines.append(f"### {label}")
        lines.append(_format_value(value))
        lines.append("")

    return "\n".join(lines).strip() or "No result returned yet."


def format_progress_output(payload: Dict[str, Any]) -> str:
    status = (payload.get("status") or "unknown").title()
    lines = [f"**Status:** {status}"]

    metadata = payload.get("metadata") or {}
    task_title = metadata.get("task_title")
    if task_title:
        lines.append(f"**Task:** {task_title}")

    progress_items = payload.get("progress") or []
    text_items = [item for item in progress_items if item.get("text")]

    if text_items:
        lines.append("")
        lines.append("**Latest progress**")
        for item in text_items[-5:]:
            role = (item.get("role") or "assistant").title()
            item_status = (item.get("status") or "unknown").lower()
            text = item.get("text", "").strip()
            if text:
                lines.append(f"- `{role}` `{item_status}`: {text}")
    else:
        lines.append("")
        lines.append("Waiting for Manus to publish progress updates...")

    return "\n".join(lines)


def _format_value(value: Any) -> str:
    if value is None:
        return "Not provided."
    if isinstance(value, dict):
        return "\n".join(
            f"- **{str(key).replace('_', ' ').title()}**: {_format_inline(subvalue)}"
            for key, subvalue in value.items()
        )
    if isinstance(value, list):
        if not value:
            return "No items."
        return "\n".join(f"- {_format_inline(item)}" for item in value)
    return str(value)


def _format_inline(value: Any) -> str:
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=True)
    if value is None:
        return "Not provided"
    return str(value)
