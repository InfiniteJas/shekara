"""
CIBA (Client-Initiated Backchannel Authentication) integration for Tier S.

Fallback: If CIBA requires a paid Auth0 plan, Tier S uses step-up auth
(same as Tier A) with an additional confirmation dialog.
"""

import httpx
import time
from dataclasses import dataclass

from app.core.config import settings


@dataclass
class CIBAResult:
    """Result of a CIBA authorization request."""
    approved: bool
    method: str  # "ciba" or "fallback_stepup"
    auth_req_id: str
    error: str | None = None


async def initiate_ciba_request(
    user_email: str,
    action: str,
    resource: str,
    risk_score: float,
    tier: str,
) -> CIBAResult:
    """Initiate a CIBA authorization request for Tier S actions.

    In production, this would call Auth0's /bc-authorize endpoint.
    For the hackathon MVP, we implement the fallback: step-up auth
    with an additional confirmation prompt.

    Args:
        user_email: Login hint for the user.
        action: Description of the action requiring approval.
        resource: Resource being acted upon.
        risk_score: Computed risk score.
        tier: Risk tier (should be "S").

    Returns:
        CIBAResult with approval status.
    """
    # Try CIBA if available
    try:
        return await _try_ciba(user_email, action, resource, risk_score, tier)
    except Exception:
        # Fallback to step-up auth simulation
        return CIBAResult(
            approved=False,
            method="fallback_stepup",
            auth_req_id="fallback",
            error="CIBA not available on current Auth0 plan. Using step-up auth fallback.",
        )


async def _try_ciba(
    user_email: str,
    action: str,
    resource: str,
    risk_score: float,
    tier: str,
) -> CIBAResult:
    """Attempt actual CIBA flow with Auth0.

    This sends a backchannel authorization request and polls for approval.
    """
    auth0_domain = settings.AUTH0_DOMAIN
    client_id = settings.AUTH0_CLIENT_ID
    client_secret = settings.AUTH0_CLIENT_SECRET

    if not all([auth0_domain, client_id, client_secret]):
        raise ValueError("Auth0 credentials not configured")

    # Step 1: Initiate backchannel authorization
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"https://{auth0_domain}/bc-authorize",
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "login_hint": user_email,
                "binding_message": f"Approve: {action} on {resource}",
                "scope": "openid",
                "authorization_details": f'[{{"type":"shekara_action","action":"{action}","resource":"{resource}","risk_score":{risk_score},"tier":"{tier}"}}]',
            },
        )

        if response.status_code != 200:
            raise Exception(f"CIBA initiation failed: {response.status_code}")

        data = response.json()
        auth_req_id = data.get("auth_req_id", "")
        poll_interval = data.get("interval", 5)

    # Step 2: Poll for approval (max 60 seconds)
    max_polls = 60 // poll_interval
    for _ in range(max_polls):
        time.sleep(poll_interval)

        async with httpx.AsyncClient() as client:
            token_response = await client.post(
                f"https://{auth0_domain}/oauth/token",
                data={
                    "grant_type": "urn:openid:params:grant-type:ciba",
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "auth_req_id": auth_req_id,
                },
            )

            if token_response.status_code == 200:
                return CIBAResult(
                    approved=True,
                    method="ciba",
                    auth_req_id=auth_req_id,
                )

            error = token_response.json().get("error", "")
            if error == "authorization_pending":
                continue
            elif error == "access_denied":
                return CIBAResult(
                    approved=False,
                    method="ciba",
                    auth_req_id=auth_req_id,
                    error="User denied the request.",
                )
            else:
                raise Exception(f"CIBA polling error: {error}")

    return CIBAResult(
        approved=False,
        method="ciba",
        auth_req_id=auth_req_id,
        error="Authorization timed out.",
    )
