"""
Google Calendar Integration
────────────────────────────
Flow:
  1. User links Google account (OAuth2).
  2. A background scheduler polls their calendar every minute.
  3. When an event's end_time passes, a LINE push is sent asking for
     a self-assessment (1-5 score + reflection).
  4. The reply is parsed and saved as an Activity.

Run requirements:
    pip install google-auth google-auth-oauthlib google-api-python-client
    pip install apscheduler line-bot-sdk
"""

import os
import json
import logging
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

logger = logging.getLogger(__name__)

SCOPES        = ["https://www.googleapis.com/auth/calendar.readonly"]
TAIPEI_TZ     = ZoneInfo("Asia/Taipei")
LOOKAHEAD_MIN = 60   # poll events that ended within the last 60 minutes


# ── OAuth2 helpers ────────────────────────────────────────────────────────────

def get_credentials(token_path: str, credentials_path: str) -> Credentials:
    """
    Returns valid OAuth2 credentials, refreshing or re-authorising as needed.
    token_path   : where to persist the token JSON (per-user in production).
    credentials_path : the client_secret JSON downloaded from GCP Console.
    """
    creds = None

    if os.path.exists(token_path):
        creds = Credentials.from_authorized_user_file(token_path, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(credentials_path, SCOPES)
            creds = flow.run_local_server(port=0)

        with open(token_path, "w") as f:
            f.write(creds.to_json())

    return creds


def build_calendar_service(creds: Credentials):
    return build("calendar", "v3", credentials=creds)


# ── Event fetching ────────────────────────────────────────────────────────────

def fetch_recently_ended_events(service, calendar_id: str = "primary") -> list[dict]:
    """
    Returns calendar events whose end time falls in the window
    (now - LOOKAHEAD_MIN, now).  Called every minute by the scheduler.
    """
    now      = datetime.now(TAIPEI_TZ)
    window_start = now - timedelta(minutes=LOOKAHEAD_MIN)

    # Google Calendar API uses RFC3339 strings
    time_min = window_start.isoformat()
    time_max = now.isoformat()

    try:
        result = service.events().list(
            calendarId   = calendar_id,
            timeMin      = time_min,
            timeMax      = time_max,
            singleEvents = True,
            orderBy      = "startTime",
            maxResults   = 50,
        ).execute()
    except HttpError as e:
        logger.error("Calendar API error: %s", e)
        return []

    events = result.get("items", [])

    # Keep only events that have *ended* (end < now)
    ended = []
    for ev in events:
        end_str = ev.get("end", {}).get("dateTime") or ev.get("end", {}).get("date")
        if not end_str:
            continue

        # Parse end time — dateTime has timezone offset, date does not
        if "T" in end_str:
            end_dt = datetime.fromisoformat(end_str).astimezone(TAIPEI_TZ)
        else:
            end_dt = datetime.fromisoformat(end_str + "T23:59:59").replace(tzinfo=TAIPEI_TZ)

        if end_dt < now:
            ev["_parsed_end"] = end_dt
            ended.append(ev)

    return ended


def parse_event_to_activity_dict(event: dict) -> dict:
    """
    Converts a raw Google Calendar event dict into the fields
    needed to create an Activity row.
    """
    start_str = event.get("start", {}).get("dateTime") or event.get("start", {}).get("date")
    end_str   = event.get("end",   {}).get("dateTime") or event.get("end",   {}).get("date")

    start_dt = datetime.fromisoformat(start_str).astimezone(TAIPEI_TZ) if "T" in start_str else None
    end_dt   = event.get("_parsed_end")

    duration = None
    if start_dt and end_dt:
        duration = int((end_dt - start_dt).total_seconds() / 60)

    return {
        "calendar_event_id": event.get("id"),
        "title":             event.get("summary", "（無標題行程）"),
        "description":       event.get("description", ""),
        "started_at":        start_dt,
        "ended_at":          end_dt,
        "duration_minutes":  duration,
        "event_source":      "calendar",
    }


# ── LINE push notification ────────────────────────────────────────────────────

def build_feedback_prompt(event_title: str, duration_minutes: int | None) -> str:
    """Builds the LINE message the user sees after an event ends."""
    duration_str = f"（{duration_minutes} 分鐘）" if duration_minutes else ""
    return (
        f"📅 剛剛的『{event_title}』{duration_str}結束了！\n\n"
        "請快速記錄一下：\n"
        "1️⃣ 自我表現評分 (1–5)？\n"
        "2️⃣ 喜歡程度    (1–5)？\n"
        "3️⃣ 這件事讓你學到了什麼？（一句話即可）\n\n"
        "💡 範例：『4 / 5 / 學到了如何用數據說服老闆』"
    )


def send_line_push(line_bot_api, user_id: str, message: str) -> None:
    """Sends a plain-text push to the LINE user."""
    from linebot.models import TextSendMessage
    try:
        line_bot_api.push_message(user_id, TextSendMessage(text=message))
        logger.info("LINE push sent to %s", user_id)
    except Exception as e:
        logger.error("Failed to send LINE push: %s", e)


# ── Feedback parser ───────────────────────────────────────────────────────────

def parse_user_feedback(text: str) -> dict | None:
    """
    Parses the user's free-text reply into structured scores.
    Accepts formats like:
        "4 / 3 / 今天學到 XYZ"
        "4, 5, 收穫很大"
        "表現4 喜歡5 學到了很多"
    Returns None if parsing fails.
    """
    import re

    # Try delimiter-separated format first (most common)
    pattern = r"(\d)\s*[/,]\s*(\d)\s*[/,]\s*(.+)"
    m = re.search(pattern, text.strip())
    if m:
        perf    = int(m.group(1))
        enjoy   = int(m.group(2))
        reflect = m.group(3).strip()
        if 1 <= perf <= 5 and 1 <= enjoy <= 5:
            return {
                "performance_score": perf,
                "enjoyment_score":   enjoy,
                "reflection_text":   reflect,
            }

    # Fallback: extract any two digits 1-5 in order
    digits = re.findall(r"\b([1-5])\b", text)
    if len(digits) >= 2:
        return {
            "performance_score": int(digits[0]),
            "enjoyment_score":   int(digits[1]),
            "reflection_text":   text,
        }

    return None


# ── Scheduler job ─────────────────────────────────────────────────────────────

def make_calendar_poller(
    user_id:       str,
    token_path:    str,
    creds_path:    str,
    line_bot_api,
    session,                # SQLAlchemy session
    notified_set: set,      # tracks already-notified event IDs (in-process cache)
):
    """
    Returns a zero-argument callable suitable for APScheduler.
    Closes over all dependencies.
    """
    from models.database import Activity

    def job():
        try:
            creds   = get_credentials(token_path, creds_path)
            service = build_calendar_service(creds)
            events  = fetch_recently_ended_events(service)
        except Exception as e:
            logger.error("Calendar poll failed for %s: %s", user_id, e)
            return

        for event in events:
            ev_id = event.get("id")
            if ev_id in notified_set:
                continue                          # already asked for feedback

            activity_data = parse_event_to_activity_dict(event)
            message       = build_feedback_prompt(
                activity_data["title"],
                activity_data["duration_minutes"],
            )

            # Persist a draft Activity (scores filled in when user replies)
            draft = Activity(
                user_id           = user_id,
                event_source      = "calendar",
                calendar_event_id = ev_id,
                title             = activity_data["title"],
                description       = activity_data.get("description", ""),
                started_at        = activity_data["started_at"],
                ended_at          = activity_data["ended_at"],
                duration_minutes  = activity_data["duration_minutes"],
                week_number       = activity_data["started_at"].isocalendar()[1]
                                    if activity_data["started_at"] else None,
                year              = activity_data["started_at"].year
                                    if activity_data["started_at"] else None,
            )
            try:
                session.add(draft)
                session.commit()
            except Exception as e:
                session.rollback()
                logger.error("DB write failed: %s", e)
                continue

            send_line_push(line_bot_api, user_id, message)
            notified_set.add(ev_id)

    return job


# ── Quick test ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    TOKEN_PATH = "token.json"
    CREDS_PATH = "client_secret.json"

    creds   = get_credentials(TOKEN_PATH, CREDS_PATH)
    service = build_calendar_service(creds)
    events  = fetch_recently_ended_events(service)

    print(f"Found {len(events)} recently ended event(s):")
    for ev in events:
        data = parse_event_to_activity_dict(ev)
        prompt = build_feedback_prompt(data["title"], data["duration_minutes"])
        print("\n" + "─" * 50)
        print(prompt)
