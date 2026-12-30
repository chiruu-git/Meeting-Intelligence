"""Google and Microsoft Calendar OAuth, event listing, and task deadline sync."""

import logging
import hashlib
from datetime import datetime, timezone, timedelta
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse, Response
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.core.database import get_db
from app.db.models.domain import ActionItem, CalendarOAuthState
from app.services.integrations.calendar_service import (
    CalendarConfigurationError,
    CalendarProviderError,
    complete_authorization,
    connection_status,
    create_authorization_url,
    get_calendar_event,
    list_upcoming_events,
    push_action_item_deadline,
)


logger = logging.getLogger(__name__)
router = APIRouter()
_VALID_PROVIDERS = {"google", "microsoft"}


def _provider_or_404(provider: str) -> str:
    normalized = provider.casefold()
    if normalized not in _VALID_PROVIDERS:
        raise HTTPException(status_code=404, detail="Calendar provider not found")
    return normalized


@router.get("/connections", summary="List connected calendar providers")
def get_connections(db: Session = Depends(get_db)) -> dict[str, object]:
    return {"connections": connection_status(db)}


@router.get("/{provider}/connect", summary="Start Calendar OAuth authorization")
def connect_calendar(provider: str, db: Session = Depends(get_db)) -> RedirectResponse:
    provider = _provider_or_404(provider)
    try:
        authorization_url = create_authorization_url(provider, db)
    except CalendarConfigurationError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return RedirectResponse(authorization_url, status_code=status.HTTP_302_FOUND)


@router.get("/{provider}/callback", summary="Complete Calendar OAuth authorization")
def calendar_callback(
    provider: str,
    db: Session = Depends(get_db),
    code: str | None = Query(default=None, min_length=1),
    state: str | None = Query(default=None, min_length=16),
    error: str | None = Query(default=None),
) -> RedirectResponse:
    provider = _provider_or_404(provider)
    if state:
        state_record = db.get(CalendarOAuthState, state)
    else:
        state_record = None
    if error:
        if state_record is not None:
            db.delete(state_record)
            db.commit()
        target = f"{settings.frontend_base_url.rstrip('/')}/?{urlencode({'calendar': provider, 'status': 'denied'})}"
        return RedirectResponse(target, status_code=status.HTTP_303_SEE_OTHER)
    if not code or not state:
        raise HTTPException(status_code=400, detail="Calendar callback is missing its authorization code or state")
    try:
        connection = complete_authorization(provider, code, state, db)
    except ValueError as exception:
        raise HTTPException(status_code=400, detail=str(exception)) from exception
    except CalendarConfigurationError as exception:
        raise HTTPException(status_code=503, detail=str(exception)) from exception
    except CalendarProviderError as exception:
        logger.warning("Calendar OAuth token exchange failed for %s: %s", provider, exception)
        raise HTTPException(status_code=502, detail=str(exception)) from exception
    target = f"{settings.frontend_base_url.rstrip('/')}/?{urlencode({'calendar': provider, 'status': 'connected', 'account': connection.account_email or ''})}"
    return RedirectResponse(target, status_code=status.HTTP_303_SEE_OTHER)


@router.get("/{provider}/events", summary="List upcoming calendar events")
def upcoming_events(provider: str, db: Session = Depends(get_db)) -> dict[str, object]:
    provider = _provider_or_404(provider)
    try:
        events = list_upcoming_events(provider, db)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except CalendarConfigurationError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except CalendarProviderError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
    return {"provider": provider, "events": events}


@router.get("/{provider}/events/{event_id:path}", summary="Read a connected calendar event")
def calendar_event(provider: str, event_id: str, db: Session = Depends(get_db)) -> dict[str, object]:
    provider = _provider_or_404(provider)
    try:
        return get_calendar_event(provider, event_id, db)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except CalendarConfigurationError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except CalendarProviderError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error


def _ics_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\\n").replace(";", "\\;").replace(",", "\\,")


def _ics_time(value: object, all_day: bool) -> str:
    if not isinstance(value, dict):
        raise ValueError("Calendar event has no valid time")
    raw = value.get("dateTime") or value.get("date")
    if not isinstance(raw, str):
        raise ValueError("Calendar event has no valid time")
    parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    if all_day or not value.get("dateTime"):
        return parsed.strftime("%Y%m%d")
    if parsed.tzinfo is None:
        if value.get("timeZone") not in (None, "UTC"):
            from zoneinfo import ZoneInfo
            parsed = parsed.replace(tzinfo=ZoneInfo(str(value["timeZone"])))
        else:
            parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _fold_ics(line: str) -> str:
    parts: list[str] = []
    current = ""
    for char in line:
        if len((current + char).encode("utf-8")) > 75:
            parts.append(current)
            current = " "
        current += char
    return "\r\n".join([*parts, current])


@router.get("/{provider}/event-file/{event_id:path}", summary="Download an existing calendar event")
def calendar_event_file(provider: str, event_id: str, db: Session = Depends(get_db)) -> Response:
    provider = _provider_or_404(provider)
    try:
        event = get_calendar_event(provider, event_id, db)
        all_day = bool(event.get("all_day")) or not bool((event.get("start") or {}).get("dateTime"))
        start = _ics_time(event.get("start"), all_day)
        end = _ics_time(event.get("end"), all_day)
    except CalendarConfigurationError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except CalendarProviderError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
    except (ValueError, KeyError) as error:
        raise HTTPException(status_code=422, detail="Event dates could not be exported") from error
    uid = hashlib.sha256(f"{provider}:{event_id}".encode()).hexdigest() + "@amip.local"
    date_type = ";VALUE=DATE" if all_day else ""
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//AMIP//Calendar Export//EN",
             "BEGIN:VEVENT", f"UID:{uid}", f"DTSTAMP:{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}",
             f"DTSTART{date_type}:{start}", f"DTEND{date_type}:{end}",
             f"SUMMARY:{_ics_escape(str(event.get('subject') or 'Untitled event'))}", "END:VEVENT", "END:VCALENDAR"]
    body = "\r\n".join(_fold_ics(line) for line in lines) + "\r\n"
    return Response(body, media_type="text/calendar; charset=utf-8", headers={
        "Content-Disposition": 'attachment; filename="amip-event.ics"', "Cache-Control": "no-store",
    })


@router.post("/{provider}/tasks/{action_item_id}", summary="Add an action-item deadline to a calendar")
def sync_action_item_deadline(
    provider: str,
    action_item_id: int,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    provider = _provider_or_404(provider)
    item = db.query(ActionItem).options(joinedload(ActionItem.meeting)).filter(ActionItem.id == action_item_id).one_or_none()
    if item is None:
        raise HTTPException(status_code=404, detail="Action item not found")
    try:
        result = push_action_item_deadline(provider, item, db)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except CalendarConfigurationError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except CalendarProviderError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
    return {"action_item_id": item.id, **result}


@router.delete("/{provider}/connection", status_code=status.HTTP_204_NO_CONTENT, summary="Disconnect a calendar")
def disconnect_calendar(provider: str, db: Session = Depends(get_db)) -> None:
    from app.db.models.domain import CalendarConnection

    provider = _provider_or_404(provider)
    connection = db.get(CalendarConnection, provider)
    if connection is None:
        raise HTTPException(status_code=404, detail="Calendar connection not found")
    db.delete(connection)
    db.commit()
    return None
