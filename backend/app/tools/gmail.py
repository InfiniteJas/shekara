"""Gmail tools — search, read, send via Token Vault."""

import json

from langchain_core.tools import tool
from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials

from auth0_ai_langchain.token_vault import get_credentials_from_token_vault
from app.core.auth0_ai import with_google_read, with_gmail_write


# ── Search (Tier C) ──

@with_google_read
@tool
def gmail_search(query: str, max_results: int = 5) -> str:
    """Search the user's Gmail inbox. Use when the user asks to find emails.

    Args:
        query: Gmail search query (e.g. 'from:boss subject:meeting').
        max_results: Maximum emails to return (default 5).
    """
    credentials = get_credentials_from_token_vault()
    creds = Credentials(token=credentials["access_token"])
    service = build("gmail", "v1", credentials=creds)

    results = service.users().messages().list(
        userId="me", q=query, maxResults=max_results
    ).execute()

    messages = results.get("messages", [])
    if not messages:
        return json.dumps({"message": "No emails found.", "emails": []})

    emails = []
    for msg_ref in messages:
        msg = service.users().messages().get(
            userId="me", id=msg_ref["id"], format="metadata",
            metadataHeaders=["Subject", "From", "Date"]
        ).execute()

        headers = {h["name"]: h["value"] for h in msg.get("payload", {}).get("headers", [])}
        emails.append({
            "id": msg_ref["id"],
            "subject": headers.get("Subject", "No subject"),
            "from": headers.get("From", "Unknown"),
            "date": headers.get("Date", ""),
            "snippet": msg.get("snippet", "")[:200],
        })

    return json.dumps({"message": f"Found {len(emails)} emails.", "emails": emails}, indent=2)


# ── Read (Tier C) ──

@with_google_read
@tool
def gmail_read_message(message_id: str) -> str:
    """Read a specific Gmail message by its ID.

    Args:
        message_id: The Gmail message ID to read.
    """
    credentials = get_credentials_from_token_vault()
    creds = Credentials(token=credentials["access_token"])
    service = build("gmail", "v1", credentials=creds)

    msg = service.users().messages().get(userId="me", id=message_id, format="full").execute()

    headers = {h["name"]: h["value"] for h in msg.get("payload", {}).get("headers", [])}

    body = ""
    payload = msg.get("payload", {})
    if "body" in payload and payload["body"].get("data"):
        import base64
        body = base64.urlsafe_b64decode(payload["body"]["data"]).decode("utf-8", errors="replace")
    elif "parts" in payload:
        for part in payload["parts"]:
            if part.get("mimeType") == "text/plain" and part.get("body", {}).get("data"):
                import base64
                body = base64.urlsafe_b64decode(part["body"]["data"]).decode("utf-8", errors="replace")
                break

    return json.dumps({
        "subject": headers.get("Subject", "No subject"),
        "from": headers.get("From", "Unknown"),
        "to": headers.get("To", ""),
        "date": headers.get("Date", ""),
        "body": body[:2000],
    }, indent=2)


# ── Send (Tier B) ──

@with_gmail_write
@tool
def gmail_send(to: str, subject: str, body: str) -> str:
    """Send an email via Gmail. Requires user consent.

    Args:
        to: Recipient email address.
        subject: Email subject line.
        body: Email body text.
    """
    import base64
    from email.mime.text import MIMEText

    credentials = get_credentials_from_token_vault()
    creds = Credentials(token=credentials["access_token"])
    service = build("gmail", "v1", credentials=creds)

    message = MIMEText(body)
    message["to"] = to
    message["subject"] = subject

    raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
    sent = service.users().messages().send(userId="me", body={"raw": raw}).execute()

    return json.dumps({
        "message": f"Email sent to {to} successfully.",
        "id": sent.get("id", ""),
        "threadId": sent.get("threadId", ""),
    })
