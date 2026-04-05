# Risk-Based Authorization for AI Agents: Patterns from Building Shekara

## The Problem: Flat Permissions Are Dangerous

When an AI agent gets an OAuth token, it typically gets **all the permissions at once**. Your calendar read token is the same token that could delete events. Your GitHub token that lists repos could also delete them.

This is the fundamental problem: flat permission models treat "read my calendar" and "delete all my repos" as the **same level of trust**. For human users, this was manageable — humans have judgment. But AI agents don't have judgment. They follow instructions, including malicious ones injected through email bodies or calendar descriptions.

## Our Approach: 2D Risk Scoring with Token Vault

We built Shekara around Auth0's Token Vault, which lets you exchange a refresh token for a **federated access token with specific, limited scopes**. This means each tool in our agent gets a different token:

- `list_events` gets a token with only `calendar.readonly`
- `gmail_send` gets a token with only `gmail.send`
- GitHub tools get tokens through a separate GitHub App connection

The risk engine scores every action on two dimensions: how dangerous the action is (severity 1-5) and what's happening around it (context multiplier). Emailing a report is Tier B (2×1 = 2.0). Emailing a report that was just read from another user's calendar is Tier A (2×2 = 4.0) because of the cross-service chain.

## Pattern: Multi-Agent Scope Isolation

Each Token Vault wrapper in `auth0_ai.py` defines a boundary. `with_calendar_read` can never produce a token that writes to Gmail. This is enforced at the OAuth level — even if the LLM is tricked into calling the wrong tool, the token simply won't have the permissions to do damage.

## Pattern: Intent Previews as Trust-Building UX

For Tier B actions, instead of silently executing, the agent shows an IntentPreview card: "I'm going to send an email to john@example.com with subject 'Meeting Notes'. Approve?" This transforms the agent from a black box into a transparent collaborator.

## Pain Points and Feedback for Auth0

The `with_token_vault` API is elegant, but documentation was sparse. We had to read source code to understand how `get_credentials_from_token_vault()` interacts with `GraphInterrupt`. The example project only covered one connection type — multi-connection setups (Google + GitHub) required experimentation.

## What We'd Do Differently

With more time, we'd implement proper thread-level state in LangGraph (using checkpointers) instead of stateless invocations, add WebSocket streaming for real-time agent responses, and build the full CIBA flow for Tier S actions on Auth0's enterprise plan.

---

*Shekara — where AI agents meet their boundaries.*
