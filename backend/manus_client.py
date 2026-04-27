import requests
import time

try:
    from .config import MANUS_API_KEY, MANUS_BASE_URL
except ImportError:
    from config import MANUS_API_KEY, MANUS_BASE_URL


HEADERS_V2 = {
    "Content-Type": "application/json",
    "x-manus-api-key": MANUS_API_KEY,
}

HEADERS_V1 = {
    "API_KEY": MANUS_API_KEY,
}


def _extract_output_text(output_items):
    if not isinstance(output_items, list):
        return None

    text_parts = []

    for item in output_items:
        for content in item.get("content", []):
            text = content.get("text")
            if text:
                text_parts.append(text)

    if not text_parts:
        return None

    return "\n".join(text_parts)


def _extract_message_text(messages):
    if not isinstance(messages, list):
        return None

    text_parts = []

    for message in messages:
        assistant_message = message.get("assistant_message") or {}
        content = assistant_message.get("content")
        if content:
            text_parts.append(content)

    if not text_parts:
        return None

    return "\n".join(text_parts)


def _extract_progress_items(output_items):
    if not isinstance(output_items, list):
        return []

    progress_items = []

    for item in output_items:
        text_parts = []
        for content in item.get("content", []):
            text = content.get("text")
            if text:
                text_parts.append(text)

        progress_items.append(
            {
                "id": item.get("id"),
                "status": item.get("status"),
                "role": item.get("role"),
                "type": item.get("type"),
                "text": "\n".join(text_parts).strip(),
            }
        )

    return progress_items


def _extract_v2_progress_items(messages):
    if not isinstance(messages, list):
        return []

    progress_items = []

    for message in messages:
        item_type = message.get("type")
        status_update = message.get("status_update") or {}
        assistant_message = message.get("assistant_message") or {}
        error_message = message.get("error_message") or {}

        text = (
            status_update.get("brief")
            or status_update.get("description")
            or assistant_message.get("content")
            or error_message.get("content")
            or ""
        )

        progress_items.append(
            {
                "id": message.get("id"),
                "status": status_update.get("agent_status") or item_type,
                "role": "assistant",
                "type": item_type,
                "text": str(text).strip(),
            }
        )

    return progress_items


def _normalize_task_response(payload):
    status = (payload.get("status") or "").lower()
    raw_output = payload.get("output")
    output_text = _extract_output_text(raw_output)

    return {
        "task": {
            "id": payload.get("id"),
            "status": status,
            "error": payload.get("error"),
            "output": output_text,
            "raw_output": raw_output,
            "progress": _extract_progress_items(raw_output),
            "metadata": payload.get("metadata", {}),
        }
    }


def _normalize_v2_task_response(detail_payload, messages_payload=None):
    task = detail_payload.get("task") or {}
    messages = (messages_payload or {}).get("messages") or []
    status = (task.get("status") or "").lower()

    status_map = {
        "stopped": "completed",
        "running": "running",
        "waiting": "running",
        "error": "failed",
    }

    return {
        "task": {
            "id": task.get("id"),
            "status": status_map.get(status, status),
            "error": task.get("error"),
            "output": _extract_message_text(messages),
            "raw_output": messages,
            "progress": _extract_v2_progress_items(messages),
            "metadata": {
                "task_title": task.get("title"),
                "task_url": task.get("task_url"),
                "credit_usage": task.get("credit_usage"),
            },
        }
    }


def create_task(message_text, project_id=None):
    url = f"{MANUS_BASE_URL}/v2/task.create"

    payload = {
        "message": {
            "content": [
                {
                    "type": "text",
                    "text": message_text,
                }
            ]
        },
        "project_id": project_id,
        "interactive_mode": False,
        "share_visibility": "private",
        "agent_profile": "manus-1.6",
    }

    for attempt in range(3):
        try:
            response = requests.post(url, json=payload, headers=HEADERS_V2, timeout=60)

            if response.status_code == 429:
                if attempt < 2:
                    time.sleep(2 * (attempt + 1))
                    continue
                return {
                    "error": "Manus API rate limit reached. Please wait a moment and try again.",
                    "status": "failed",
                }

            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            return {
                "error": str(e),
                "status": "failed",
            }


def get_task(task_id):
    v2_result = get_task_v2(task_id)
    v2_task = v2_result.get("task", {})
    if v2_task.get("status") or not v2_result.get("error"):
        return v2_result

    url = f"{MANUS_BASE_URL}/v1/tasks/{task_id}"

    try:
        response = requests.get(url, headers=HEADERS_V1, timeout=60)

        if response.status_code == 429:
            return {
                "error": "Manus API rate limit reached while checking task status. Please retry shortly.",
                "status": "failed",
            }

        response.raise_for_status()
        return _normalize_task_response(response.json())
    except requests.exceptions.RequestException as e:
        return {
            "error": str(e),
            "status": "failed",
        }


def get_task_v2(task_id):
    detail_url = f"{MANUS_BASE_URL}/v2/task.detail"
    messages_url = f"{MANUS_BASE_URL}/v2/task.listMessages"

    try:
        detail_response = requests.get(
            detail_url,
            params={"task_id": task_id},
            headers=HEADERS_V2,
            timeout=60,
        )

        if detail_response.status_code == 429:
            return {
                "error": "Manus API rate limit reached while checking task status. Please retry shortly.",
                "status": "failed",
            }

        detail_response.raise_for_status()
        detail_payload = detail_response.json()

        messages_response = requests.get(
            messages_url,
            params={
                "task_id": task_id,
                "order": "desc",
                "limit": 200,
                "slides_format": "pptx",
            },
            headers=HEADERS_V2,
            timeout=60,
        )

        if messages_response.status_code == 429:
            return _normalize_v2_task_response(detail_payload)

        messages_response.raise_for_status()
        return _normalize_v2_task_response(detail_payload, messages_response.json())
    except requests.exceptions.RequestException as e:
        return {
            "error": str(e),
            "status": "failed",
        }
