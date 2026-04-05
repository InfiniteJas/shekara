"""Google Calendar tools — list events (Tier C) and create event (Tier B)."""

import json
from datetime import datetime, timezone, timedelta

from langchain_core.tools import tool
from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials

from auth0_ai_langchain.token_vault import get_credentials_from_token_vault
from app.core.auth0_ai import with_calendar_read, with_calendar_write


# ── List Events (Tier C — read only) ──

@with_calendar_read
@tool
def list_upcoming_events(max_results: int = 10) -> str:
    """List the user's upcoming Google Calendar events. Use when the user asks about their schedule, meetings, or calendar.

    Args:
        max_results: Maximum number of events to return (default 10).
    """
    credentials = get_credentials_from_token_vault()
    access_token = credentials["access_token"]

    creds = Credentials(token=access_token)
    service = build("calendar", "v3", credentials=creds)

    now = datetime.now(timezone.utc).isoformat()
    events_result = (
        service.events()
        .list(
            calendarId="primary",
            timeMin=now,
            maxResults=max_results,
            singleEvents=True,
            orderBy="startTime",
        )
        .execute()
    )

    events = events_result.get("items", [])
    if not events:
        return json.dumps({"message": "No upcoming events found.", "events": []})

    formatted_events = []
    for event in events:
        start = event["start"].get("dateTime", event["start"].get("date"))
        end = event["end"].get("dateTime", event["end"].get("date"))
        formatted_events.append({
            "summary": event.get("summary", "No title"),
            "start": start,
            "end": end,
            "location": event.get("location", ""),
            "description": event.get("description", "")[:200],
            "attendees": [a.get("email", "") for a in event.get("attendees", [])][:5],
        })

    return json.dumps(
        {"message": f"Found {len(formatted_events)} upcoming events.", "events": formatted_events},
        indent=2,
    )


# ── Create Event (Tier B — write, requires consent) ──

@with_calendar_write
@tool
def calendar_create_event(
    title: str,
    date: str,
    time: str = "09:00",
    duration_minutes: int = 60,
    attendees: str = "",
    description: str = "",
) -> str:
    """Create a new Google Calendar event. Requires user consent. Provide date as YYYY-MM-DD and time as HH:MM.

    Args:
        title: Event title/summary.
        date: Date in YYYY-MM-DD format.
        time: Start time in HH:MM format (24h).
        duration_minutes: Duration in minutes (default 60).
        attendees: Comma-separated email addresses of attendees.
        description: Event description.
    """
    credentials = get_credentials_from_token_vault()
    creds = Credentials(token=credentials["access_token"])
    service = build("calendar", "v3", credentials=creds)

    start_dt = datetime.strptime(f"{date} {time}", "%Y-%m-%d %H:%M")
    end_dt = start_dt + timedelta(minutes=duration_minutes)

    event_body: dict = {
        "summary": title,
        "description": description,
        "start": {"dateTime": start_dt.isoformat(), "timeZone": "UTC"},
        "end": {"dateTime": end_dt.isoformat(), "timeZone": "UTC"},
    }

    if attendees:
        event_body["attendees"] = [
            {"email": e.strip()} for e in attendees.split(",") if e.strip()
        ]

    created = service.events().insert(calendarId="primary", body=event_body).execute()

    return json.dumps({
        "message": f"Event '{title}' created successfully.",
        "id": created.get("id", ""),
        "link": created.get("htmlLink", ""),
        "start": created.get("start", {}).get("dateTime", ""),
        "end": created.get("end", {}).get("dateTime", ""),
    })
