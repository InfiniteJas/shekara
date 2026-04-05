"""Auth0 AI client and Token Vault configurations for each scope level."""

from auth0_ai_langchain.auth0_ai import Auth0AI
from app.core.config import settings

# Initialize Auth0 AI client — reads AUTH0_DOMAIN, AUTH0_CLIENT_ID, AUTH0_CLIENT_SECRET from env
auth0_ai = Auth0AI()

# ══════════════════════════════════════════════════
# Token Vault wrappers — each defines different OAuth scopes.
# Tools wrapped with these get tokens with ONLY these scopes.
# ══════════════════════════════════════════════════

# ── Reader: Google read-only ──
with_google_read = auth0_ai.with_token_vault(
    connection="google-oauth2",
    scopes=[
        "openid",
        "https://www.googleapis.com/auth/gmail.readonly",
        "https://www.googleapis.com/auth/calendar.readonly",
    ],
    authorization_params={"access_type": "offline", "prompt": "consent"}
)

# ── Reader: Google Calendar read-only ──
with_calendar_read = auth0_ai.with_token_vault(
    connection="google-oauth2",
    scopes=[
        "openid",
        "https://www.googleapis.com/auth/calendar.readonly",
    ],
    authorization_params={"access_type": "offline", "prompt": "consent"}
)

# ── Writer: Gmail send ──
with_gmail_write = auth0_ai.with_token_vault(
    connection="google-oauth2",
    scopes=[
        "openid",
        "https://www.googleapis.com/auth/gmail.send",
    ],
    authorization_params={"access_type": "offline", "prompt": "consent"}
)

# ── Writer: Google Calendar write ──
with_calendar_write = auth0_ai.with_token_vault(
    connection="google-oauth2",
    scopes=[
        "openid",
        "https://www.googleapis.com/auth/calendar.events",
    ],
    authorization_params={"access_type": "offline", "prompt": "consent"}
)

# ── GitHub — scopes set in GitHub App config, not Token Vault ──
with_github = auth0_ai.with_token_vault(
    connection="github",
    scopes=[],  # Fine-grained perms set in GitHub App
)
