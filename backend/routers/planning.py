"""Phase 1: 企画壁打ち API"""

from __future__ import annotations

import json

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from backend.prompts.planning import get_planning_system_prompt
from backend.services.interview_manager import (
    create_session,
    get_session,
    add_planning_message,
    finalize_plan,
)
from backend.services.llm_client import chat_completion_stream
from backend.services.planning_state_machine import (
    generate_surface,
    process_action,
    TOTAL_STEPS,
)

router = APIRouter()


class ChatRequest(BaseModel):
    session_id: str
    message: str


class FinalizeRequest(BaseModel):
    session_id: str
    plan: dict


@router.post("/start")
async def start_planning():
    """新規企画セッションを作成"""
    session = create_session()
    return {"session_id": session["id"], "phase": session["phase"]}


@router.post("/chat")
async def planning_chat(req: ChatRequest):
    """企画壁打ちチャット（SSEストリーミング）"""
    session = get_session(req.session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    add_planning_message(req.session_id, "user", req.message)

    system_prompt = get_planning_system_prompt()
    messages = [{"role": "system", "content": system_prompt}]
    messages.extend(
        {"role": m["role"], "content": m["content"]}
        for m in session["planning_history"]
    )
    messages.append({"role": "user", "content": req.message})

    async def event_generator():
        full_response = ""
        async for chunk in chat_completion_stream(messages):
            full_response += chunk
            yield {"event": "message", "data": json.dumps({"content": chunk}, ensure_ascii=False)}
        add_planning_message(req.session_id, "assistant", full_response)
        yield {"event": "done", "data": json.dumps({"full_content": full_response}, ensure_ascii=False)}

    return EventSourceResponse(event_generator())


class SurfaceRequest(BaseModel):
    session_id: str


class ActionRequest(BaseModel):
    session_id: str
    action: dict  # {"name": str, "context": dict}


@router.post("/surface")
async def get_planning_surface(req: SurfaceRequest):
    """現在のステップの A2UI サーフェスを取得（SSE ストリーミング）"""
    session = get_session(req.session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    state = session.get("planning_state", {"current_step": 1})
    step = state["current_step"]

    if step > TOTAL_STEPS:
        return {"status": "completed", "session_id": req.session_id}

    messages = generate_surface(step, session)

    async def event_generator():
        for msg in messages:
            yield {
                "event": "a2ui",
                "data": json.dumps(msg, ensure_ascii=False),
            }
        yield {
            "event": "done",
            "data": json.dumps({"step": step, "total_steps": TOTAL_STEPS}, ensure_ascii=False),
        }

    return EventSourceResponse(event_generator())


@router.post("/action")
async def handle_planning_action(req: ActionRequest):
    """ユーザーアクションを処理し、次のサーフェスを返す（SSE ストリーミング）"""
    session = get_session(req.session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    action_name = req.action.get("name", "")
    context = req.action.get("context", {})

    next_step, messages = await process_action(req.session_id, action_name, context)

    if next_step > TOTAL_STEPS:
        # 完了 → フロントエンドに完了シグナル
        async def done_generator():
            yield {
                "event": "done",
                "data": json.dumps({
                    "step": next_step,
                    "total_steps": TOTAL_STEPS,
                    "completed": True,
                    "session_id": req.session_id,
                }, ensure_ascii=False),
            }
        return EventSourceResponse(done_generator())

    async def event_generator():
        for msg in messages:
            yield {
                "event": "a2ui",
                "data": json.dumps(msg, ensure_ascii=False),
            }
        yield {
            "event": "done",
            "data": json.dumps({"step": next_step, "total_steps": TOTAL_STEPS}, ensure_ascii=False),
        }

    return EventSourceResponse(event_generator())


@router.post("/finalize")
async def finalize_planning(req: FinalizeRequest):
    """企画を確定しplan.jsonを保存"""
    session = get_session(req.session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    updated = finalize_plan(req.session_id, req.plan)
    return {"session_id": updated["id"], "phase": updated["phase"], "plan": req.plan}


@router.get("/{session_id}")
async def get_planning_session(session_id: str):
    """セッション情報を取得"""
    session = get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return {
        "session_id": session["id"],
        "phase": session["phase"],
        "planning_history": session["planning_history"],
        "plan": session.get("plan"),
    }
