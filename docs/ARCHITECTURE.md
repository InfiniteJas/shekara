# Architecture — Shekara

## System Overview

Shekara is a three-layer system: **Frontend** (Next.js) → **Backend** (FastAPI + LangGraph) → **Auth0 Token Vault** (scoped token exchange).

## Data Flow

### 1. User sends a message
```
Browser → Next.js API Route → FastAPI /api/chat → LangGraph Agent → Tool
```

### 2. Tool needs a token
```
Tool calls get_credentials_from_token_vault()
  → Auth0AI uses refresh_token from user session
  → Token Vault exchanges for a federated access token
  → Token has ONLY the scopes defined in with_xxx wrapper
  → Tool uses token to call Google/GitHub API
```

### 3. Risk classification
```
Tool executes → risk_engine.classify(tool_name, params, history)
  → severity = TOOL_SEVERITY[tool] (1-5)
  → multiplier = compute_context_multiplier(params, history)
  → score = severity × multiplier
  → tier = C (≤2.0) | B (≤4.0) | A (≤8.0) | S (>8.0)
  → audit_logger.log(tool, tier, ...)
```

### 4. Response to user
```
Agent response + risk_info → API response → Frontend
  → ChatWindow shows message + RiskBadge
  → If Tier B+: IntentPreview card shown
  → Audit trail updated in real-time
```

## File Structure

```
shekara/
├── README.md
├── docs/
│   ├── SECURITY.md          # OWASP LLM Top 10 mapping
│   └── ARCHITECTURE.md      # This file
├── backend/
│   ├── pyproject.toml        # Dependencies
│   ├── langgraph.json        # LangGraph config
│   ├── .env                  # Credentials (not committed)
│   └── app/
│       ├── main.py           # FastAPI app + CORS + error handler
│       ├── core/
│       │   ├── config.py     # Env vars → Settings
│       │   ├── auth0_ai.py   # Token Vault wrappers per scope
│       │   ├── risk_engine.py # 2D risk scoring
│       │   ├── sanitizer.py  # Anti-prompt-injection
│       │   └── ciba.py       # CIBA integration (Tier S)
│       ├── tools/
│       │   ├── google_calendar.py  # list + create events
│       │   ├── gmail.py            # search + read + send
│       │   ├── github.py           # repos + issues + PRs + create
│       │   └── audit.py            # Audit logger + PII redaction
│       ├── agents/
│       │   └── assistant.py   # LangGraph ReAct agent (9 tools)
│       └── api/routes/
│           ├── chat.py        # POST /api/chat
│           └── audit.py       # GET /api/audit, /api/audit/stats
└── frontend/
    ├── package.json
    ├── .env.local            # Auth0 + backend URL
    └── src/
        ├── middleware.ts      # Auth0 v4 route handler
        ├── lib/auth0.ts       # Auth0Client config
        ├── app/
        │   ├── page.tsx       # Main chat page
        │   ├── layout.tsx     # Root layout (dark theme)
        │   ├── audit/page.tsx     # Audit trail page
        │   ├── dashboard/page.tsx # Permission dashboard
        │   ├── auth/[auth0]/route.ts  # Auth0 routes
        │   └── api/
        │       ├── chat/route.ts          # Chat proxy
        │       └── audit-proxy/           # Audit proxy
        └── components/
            ├── ChatWindow.tsx             # Chat UI
            ├── RiskBadge.tsx              # Tier badge (C/B/A/S)
            ├── IntentPreview.tsx          # Action preview card
            ├── TokenVaultInterruptHandler.tsx  # Consent prompt
            ├── AuditTrail.tsx             # Audit table + filters
            └── PermissionDashboard.tsx    # Connected accounts
```

## Token Vault Scope Isolation

| Wrapper | Connection | Scopes | Used By |
|---------|-----------|--------|---------|
| `with_calendar_read` | google-oauth2 | `calendar.readonly` | `list_upcoming_events` |
| `with_calendar_write` | google-oauth2 | `calendar.events` | `calendar_create_event` |
| `with_google_read` | google-oauth2 | `gmail.readonly`, `calendar.readonly` | `gmail_search`, `gmail_read_message` |
| `with_gmail_write` | google-oauth2 | `gmail.send` | `gmail_send` |
| `with_github` | github | (app permissions) | All GitHub tools |

## Risk Engine Details

### Severity Map (static per tool)
| Severity | Tools |
|----------|-------|
| 1 (read) | `list_upcoming_events`, `gmail_search`, `gmail_read_message`, `github_list_repos`, `github_list_issues`, `github_list_prs` |
| 2 (create) | `calendar_create_event`, `gmail_create_draft`, `github_create_issue`, `github_comment` |
| 4 (send/modify) | `gmail_send`, `calendar_delete_event`, `github_merge_pr` |
| 5 (destructive) | `gmail_bulk_send`, `github_delete_repo` |

### Context Multipliers (dynamic per call)
| Trigger | Multiplier | Detection |
|---------|-----------|-----------|
| PII detected | ×1.5 | Regex: emails, phones, SSNs, credit cards |
| Cross-service chain | ×2.0 | Last 5 actions span 2+ services |
| Bulk operation | ×2.5 | Keywords: "bulk", "all", "batch", "mass" |
