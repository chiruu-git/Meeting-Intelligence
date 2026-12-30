"""Create and update AMIP action items in a configured Notion database."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any
from urllib.parse import quote
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import requests

from app.core.config import settings
from app.db.models.domain import ActionItem


logger = logging.getLogger(__name__)
NOTION_API_BASE = "https://api.notion.com/v1"
NOTION_API_VERSION = "2026-03-11"
HTTP_TIMEOUT_SECONDS = 20
MAX_RICH_TEXT_LENGTH = 2_000


class NotionConfigurationError(RuntimeError):
    """Notion integration credentials or target database are missing."""


class NotionProviderError(RuntimeError):
    """Notion rejected or could not complete an API request."""


def _configuration() -> tuple[str, str]:
    token_value = settings.notion_api_key
    token = token_value.get_secret_value().strip() if token_value else ""
    data_source_id = (settings.notion_data_source_id or "").strip()
    if not token or token.casefold().startswith("replace-with"):
        raise NotionConfigurationError("Notion is not configured. Set NOTION_API_KEY in backend/.env.")
    if not data_source_id:
        raise NotionConfigurationError("Notion is not configured. Set NOTION_DATA_SOURCE_ID in backend/.env.")
    try:
        data_source_id = str(UUID(data_source_id))
    except ValueError as error:
        raise NotionConfigurationError("NOTION_DATA_SOURCE_ID must be the UUID of the target Notion data source") from error
    return token, data_source_id


def _request(method: str, path: str, token: str, **kwargs: Any) -> dict[str, Any]:
    headers = dict(kwargs.pop("headers", {}))
    headers.update({
        "Authorization": f"Bearer {token}",
        "Notion-Version": NOTION_API_VERSION,
        "Content-Type": "application/json",
        "Accept": "application/json",
    })
    try:
        response = requests.request(
            method,
            f"{NOTION_API_BASE}{path}",
            headers=headers,
            timeout=HTTP_TIMEOUT_SECONDS,
            **kwargs,
        )
    except requests.Timeout as error:
        raise TimeoutError("Notion did not respond before the request timed out") from error
    except requests.RequestException as error:
        raise NotionProviderError("Could not connect to Notion") from error

    if not response.ok:
        status_code = response.status_code
        logger.warning("Notion API request failed (upstream_status=%s)", status_code)
        if status_code == 401:
            detail = "Notion rejected the integration token; verify NOTION_API_KEY."
        elif status_code == 403:
            detail = "Notion denied access; share the target database with the AMIP integration."
        elif status_code == 404:
            detail = "The Notion database or synced page was not found; verify its ID and integration access."
        elif status_code == 429:
            detail = "Notion rate limit reached; wait briefly and retry."
        else:
            detail = f"Notion API request failed (HTTP {status_code})."
        raise NotionProviderError(detail)
    if not response.content:
        return {}
    try:
        payload = response.json()
    except ValueError as error:
        raise NotionProviderError("Notion returned an invalid response") from error
    if not isinstance(payload, dict):
        raise NotionProviderError("Notion returned an invalid response")
    return payload


def _normalized_property_name(value: str) -> str:
    return " ".join(value.casefold().replace("_", " ").replace("-", " ").split())


def _find_property(
    properties: dict[str, Any],
    names: tuple[str, ...],
    allowed_types: set[str],
) -> tuple[str, dict[str, Any]] | None:
    normalized_names = {_normalized_property_name(name) for name in names}
    for name, definition in properties.items():
        if (
            isinstance(name, str)
            and _normalized_property_name(name) in normalized_names
            and isinstance(definition, dict)
            and definition.get("type") in allowed_types
        ):
            return name, definition
    return None


def _rich_text(value: str) -> list[dict[str, Any]]:
    clipped = value[:MAX_RICH_TEXT_LENGTH]
    return [{"type": "text", "text": {"content": clipped}}] if clipped else []


def _status_value(definition: dict[str, Any], value: str) -> dict[str, Any] | None:
    property_type = definition.get("type")
    configuration = definition.get(property_type, {})
    options = configuration.get("options", []) if isinstance(configuration, dict) else []
    if not isinstance(options, list):
        return None
    target = value.casefold()
    for option in options:
        if isinstance(option, dict) and isinstance(option.get("name"), str):
            if option["name"].casefold() == target:
                return {property_type: {"name": option["name"]}}
    return None


def _due_date_value(action_item: ActionItem) -> dict[str, Any] | None:
    if action_item.due_date is None:
        return None
    if action_item.due_time is None:
        return {"date": {"start": action_item.due_date.isoformat()}}
    try:
        timezone = ZoneInfo(settings.reminder_timezone)
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise NotionConfigurationError(
            "REMINDER_TIMEZONE must be a valid IANA timezone to sync timed deadlines"
        ) from error
    due = datetime.combine(action_item.due_date, action_item.due_time, tzinfo=timezone)
    return {"date": {"start": due.isoformat()}}


def _build_page_properties(
    action_item: ActionItem,
    meeting_title: str,
    database_properties: dict[str, Any],
) -> dict[str, Any]:
    title_property = next(
        (
            (name, definition)
            for name, definition in database_properties.items()
            if isinstance(definition, dict) and definition.get("type") == "title"
        ),
        None,
    )
    if title_property is None:
        raise NotionProviderError("The selected Notion database must contain a title property")

    properties: dict[str, Any] = {
        title_property[0]: {"title": _rich_text(action_item.description)},
    }
    owner_property = _find_property(database_properties, ("Owner", "Assignee"), {"rich_text"})
    if owner_property and action_item.owner:
        properties[owner_property[0]] = {"rich_text": _rich_text(action_item.owner)}

    due_property = _find_property(database_properties, ("Due date", "Deadline", "Due"), {"date"})
    due_value = _due_date_value(action_item)
    if due_property and due_value:
        properties[due_property[0]] = due_value

    status_property = _find_property(database_properties, ("Status", "Task status"), {"status", "select"})
    if status_property:
        status_value = getattr(action_item.status, "value", str(action_item.status))
        property_value = _status_value(status_property[1], status_value)
        if property_value is not None:
            properties[status_property[0]] = property_value

    meeting_property = _find_property(database_properties, ("Meeting", "Source meeting"), {"rich_text"})
    if meeting_property and meeting_title:
        properties[meeting_property[0]] = {"rich_text": _rich_text(meeting_title)}

    task_id_property = _find_property(database_properties, ("AMIP Task ID", "Task ID"), {"rich_text", "number"})
    if task_id_property:
        if task_id_property[1]["type"] == "number":
            properties[task_id_property[0]] = {"number": action_item.id}
        else:
            properties[task_id_property[0]] = {"rich_text": _rich_text(str(action_item.id))}
    return properties


def sync_action_item_to_notion(action_item: ActionItem, meeting_title: str) -> dict[str, Any]:
    """Create a Notion database row or update the row previously linked to the task."""
    token, data_source_id = _configuration()
    data_source = _request("GET", f"/data_sources/{quote(data_source_id, safe='')}", token)
    database_properties = data_source.get("properties")
    if not isinstance(database_properties, dict):
        raise NotionProviderError("Notion did not return the configured database schema")
    properties = _build_page_properties(action_item, meeting_title, database_properties)

    if action_item.notion_page_id:
        page = _request(
            "PATCH",
            f"/pages/{quote(action_item.notion_page_id, safe='')}",
            token,
            json={"properties": properties},
        )
        updated = True
    else:
        page = _request(
            "POST",
            "/pages",
            token,
            json={
                "parent": {"type": "data_source_id", "data_source_id": data_source_id},
                "properties": properties,
            },
        )
        updated = False

    page_id = page.get("id")
    page_url = page.get("url")
    if not isinstance(page_id, str) or not isinstance(page_url, str):
        raise NotionProviderError("Notion created the task page but returned no usable page link")
    return {
        "notion_page_id": page_id,
        "notion_page_url": page_url,
        "updated": updated,
    }
