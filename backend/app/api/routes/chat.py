"""Chat API route with risk classification."""

import uuid

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from langgraph.types import Interrupt

from app.core.risk_engine import classify, RiskResult

router = APIRouter()


class ChatRequest(BaseModel):
    """Incoming chat message."""
    message: str
    thread_id: str | None = None
    refresh_token: str | None = None


class RiskInfo(BaseModel):
    """Risk classification info sent to frontend."""
    tool: str
    service: str
    tier: str
    score: float
    severity: int
    multiplier: float
    triggers: list[str]


class ChatResponse(BaseModel):
    """Response from the agent."""
    response: str
    thread_id: str
    risk: RiskInfo | None = None
    interrupt: dict | None = None


@router.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """Send a message to the Shekara agent and get a response."""
    from app.agents.assistant import graph

    thread_id = request.thread_id or str(uuid.uuid4())

    try:
        config = {
            "configurable": {
                "thread_id": thread_id,
                "_credentials": {
                    "refresh_token": request.refresh_token or "",
                },
            },
        }

        # Check if we were interrupted previously
        state = graph.get_state(config)
        is_interrupted = state.tasks and state.tasks[0].interrupts

        if is_interrupted:
            try:
                from langgraph.types import Command
                result = await graph.ainvoke(Command(resume=True), config=config)
            except (ImportError, TypeError, Exception):
                # Fallback for older LangGraph versions where None resumes
                result = await graph.ainvoke(None, config=config)
        else:
            result = await graph.ainvoke(
                {"messages": [("human", request.message)]},
                config=config,
            )

        # Check if the graph halted due to an Auth0 Token Vault interrupt
        state = graph.get_state(config)
        if state.tasks and state.tasks[0].interrupts:
            interrupt_val = state.tasks[0].interrupts[0].value
            print(f"[DEBUG] Interrupt triggered with value: {interrupt_val}")
            return ChatResponse(
                response="🔐 I need permission to access your connected accounts. Please check the consent prompt.",
                thread_id=thread_id,
                interrupt=interrupt_val,
            )

        messages = result.get("messages", [])

        # Debug: print all message types to see what's happening
        print(f"[DEBUG] Got {len(messages)} messages:")
        for i, msg in enumerate(messages):
            msg_type = getattr(msg, "type", "unknown")
            content = getattr(msg, "content", "")
            name = getattr(msg, "name", "")
            has_tool_calls = bool(getattr(msg, "tool_calls", []))
            content_preview = str(content)[:80] if content else "(empty)"
            print(f"  [{i}] type={msg_type} name={name} tool_calls={has_tool_calls} content={content_preview}")

        # Extract AI response — find the LAST AI message with actual text content
        ai_response = ""
        last_tool_call = None

        for msg in reversed(messages):
            msg_type = getattr(msg, "type", "unknown")

            # Find tool calls for risk classification
            if msg_type == "tool" and last_tool_call is None:
                last_tool_call = getattr(msg, "name", None)

            # Find AI response with actual text content (not just tool_calls)
            if msg_type == "ai" and not ai_response:
                content = getattr(msg, "content", "")
                # Content can be a string or a list
                if isinstance(content, str) and content.strip():
                    ai_response = content
                elif isinstance(content, list):
                    # Extract text blocks from content list
                    text_parts = []
                    for block in content:
                        if isinstance(block, dict) and block.get("type") == "text":
                            text_parts.append(block["text"])
                        elif isinstance(block, str):
                            text_parts.append(block)
                    if text_parts:
                        ai_response = "\n".join(text_parts)

        # Classify the tool that was used (if any)
        risk_info = None
        if last_tool_call:
            risk_result: RiskResult = classify(last_tool_call)
            risk_info = RiskInfo(
                tool=risk_result.tool,
                service=risk_result.service,
                tier=risk_result.tier,
                score=risk_result.score,
                severity=risk_result.severity,
                multiplier=risk_result.multiplier,
                triggers=risk_result.escalation_triggers,
            )

        return ChatResponse(
            response=ai_response or "I'm not sure how to respond to that.",
            thread_id=thread_id,
            risk=risk_info,
        )

    except Exception as e:
        import traceback
        traceback.print_exc()

        # Check if it's a Token Vault interrupt (needs consent)
        if "interrupt" in str(e).lower() or isinstance(e, (Interrupt,)):
            return ChatResponse(
                response="🔐 I need permission to access your connected accounts. Please check the consent prompt.",
                thread_id=thread_id,
            )

        error_msg = str(e)
        if "authorization" in error_msg.lower() or "token" in error_msg.lower():
            raise HTTPException(
                status_code=401,
                detail="Authorization required. Please connect your account.",
            )
        raise HTTPException(
            status_code=500,
            detail="An error occurred while processing your request.",
        )
