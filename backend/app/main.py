"""Shekara backend — FastAPI application."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.api.routes.chat import router as chat_router
from app.api.routes.audit import router as audit_router

import logging
logging.basicConfig(level=logging.INFO)


# ===== MONKEY PATCH AUTH0 AI LANGCHAIN ======
from auth0_ai.authorizers.token_vault_authorizer import TokenVaultAuthorizerBase
from auth0_ai.credentials import TokenResponse
import urllib.parse
import logging
import requests
import os

original_get_access_token_impl = TokenVaultAuthorizerBase.get_access_token_impl

async def patched_get_access_token_impl(self, *args, **kwargs) -> TokenResponse | None:
    print("\n[PATCH] Using Python Monkey-Patch for Token Vault!")
    refresh_supplied = self.params.refresh_token.value is not None
    if refresh_supplied:
        subject_token = await self.get_refresh_token(*args, **kwargs)
    else:
        subject_token = await self.get_user_access_token(*args, **kwargs)

    if not subject_token:
        return None

    domain = self.auth0["domain"]
    client_id = self.auth0["client_id"]
    client_secret = self.auth0["client_secret"]
    
    _local_store_method = __import__("auth0_ai.authorizers.token_vault_authorizer", fromlist=["_get_local_storage"])._get_local_storage
    connection = _local_store_method()["connection"]

    try:
        # 1. Exchange nextjs refresh_token -> access_token
        res = requests.post(f"https://{domain}/oauth/token", json={
            "grant_type": "refresh_token",
            "client_id": client_id,
            "client_secret": client_secret,
            "refresh_token": subject_token
        })
        user_at = res.json().get("access_token")
        
        # 2. Get user id from userinfo
        ui_res = requests.get(f"https://{domain}/userinfo", headers={"Authorization": f"Bearer {user_at}"})
        user_id = ui_res.json().get("sub")
        print(f"[PATCH] Found User ID: {user_id}")
        
        # 3. Get M2M token
        m2m_res = requests.post(f"https://{domain}/oauth/token", json={
            "client_id": client_id,
            "client_secret": client_secret,
            "audience": f"https://{domain}/api/v2/",
            "grant_type": "client_credentials"
        })
        m2m_token = m2m_res.json().get("access_token")

        # 4. Fetch User Profile
        prof_res = requests.get(f"https://{domain}/api/v2/users/{urllib.parse.quote(user_id)}", headers={"Authorization": f"Bearer {m2m_token}"})
        profile = prof_res.json()
        
        target_identity = None
        for ident in profile.get("identities", []):
            if ident.get("connection") == connection:
                target_identity = ident
                break
                
        if target_identity and target_identity.get("access_token"):
            print("[PATCH] Successfully intercepted and extracted IdP token!")
            return TokenResponse(
                access_token=target_identity["access_token"],
                expires_in=3600,
                scope=self.params.scopes,
                token_type="Bearer",
                id_token="",
                refresh_token=target_identity.get("refresh_token", "")
            )
        else:
            raise Exception("No identity found in Management API either.")
            
    except Exception as e:
        print(f"[PATCH ERROR]: {e}")
        from auth0_ai.interrupts.token_vault_interrupt import TokenVaultError
        raise TokenVaultError("Federated connection Refresh Token not found.")

TokenVaultAuthorizerBase.get_access_token_impl = patched_get_access_token_impl
# ==========================================


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup/shutdown lifecycle."""
    missing = settings.validate()
    if missing:
        print(f"⚠️  Missing env vars: {', '.join(missing)}")
        print("   Fill them in backend/.env before using Token Vault features.")
    else:
        print("✅ All env vars loaded successfully.")
    print(f"🛡️  Shekara backend starting...")
    print(f"   Frontend URL: {settings.FRONTEND_URL}")
    yield
    print("👋 Shekara backend shutting down.")


app = FastAPI(
    title="Shekara API",
    description="Security-first AI agent with risk-scored authorization",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS — allow frontend origin
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL, "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global error handler — no stack traces to client
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Never expose stack traces to the client."""
    error_msg = str(exc).lower()
    if "authorization" in error_msg or "token" in error_msg:
        return JSONResponse(
            status_code=401,
            content={"detail": "Authorization required. Please connect your account."},
        )
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal error occurred. Please try again."},
    )

# Register routes
app.include_router(chat_router)
app.include_router(audit_router)


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "ok", "service": "shekara-backend"}
