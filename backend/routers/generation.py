"""記事・議事録生成 API"""

from __future__ import annotations

import json

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from backend.prompts.interview import _extract_people
from backend.services.interview_manager import (
    get_session,
    save_transcript,
    save_article,
    save_person_transcript,
    _ensure_interviews,
)
from backend.services.article_generator import (
    generate_transcript,
    generate_article,
    generate_person_transcript,
    generate_merged_article,
)

router = APIRouter()


class GenerateRequest(BaseModel):
    session_id: str


class RegenerateRequest(BaseModel):
    session_id: str
    instructions: str = ""


def _progress_event(step: int, total_steps: int, label: str) -> dict:
    """SSE progress イベントを構築"""
    return {
        "event": "progress",
        "data": json.dumps(
            {"step": step, "total_steps": total_steps, "label": label},
            ensure_ascii=False,
        ),
    }


def _done_event(session_id: str) -> dict:
    """SSE done イベントを構築"""
    return {
        "event": "done",
        "data": json.dumps({"session_id": session_id}, ensure_ascii=False),
    }


@router.post("/generate")
async def generate(req: GenerateRequest):
    """インタビュー完了後、議事録と記事を生成する（SSEで進捗通知）"""
    session = get_session(req.session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    plan = session.get("plan")
    if not plan:
        raise HTTPException(status_code=400, detail="Plan not finalized")

    people = _extract_people(plan)

    if len(people) <= 1:
        # --- シングルパーソン ---
        history = session.get("interview_history", [])
        if len(history) < 2:
            raise HTTPException(
                status_code=400, detail="Interview history too short"
            )

        async def single_generator():
            total = 3
            yield _progress_event(1, total, "議事録を生成中...")
            transcript = await generate_transcript(plan, history)
            save_transcript(req.session_id, transcript)

            yield _progress_event(2, total, "引用・要点を抽出中...")
            # generate_article は内部で Pass1 → Pass2 を実行
            article = await generate_article(plan, history)
            save_article(req.session_id, article)

            yield _progress_event(3, total, "記事の生成が完了しました")
            yield _done_event(req.session_id)

        return EventSourceResponse(single_generator())

    # --- マルチパーソン ---
    session = _ensure_interviews(session)
    interviews = session.get("interviews", {})

    per_person_data: list[tuple[dict, list[dict]]] = []
    for i, person in enumerate(people):
        iv = interviews.get(str(i), {})
        history = iv.get("interview_history", [])
        if len(history) < 2:
            raise HTTPException(
                status_code=400,
                detail=f"{person.get('name', '')}さんのインタビューが未完了または短すぎます",
            )
        per_person_data.append((person, history))

    async def multi_generator():
        # total = 人数(議事録) + 1(統合) + 1(引用抽出) + 1(記事執筆) = len(people) + 3
        # ただし統合は瞬時なので引用抽出と記事執筆の2ステップに集約
        # total = 人数 + 2 (引用抽出 + 記事執筆)
        total = len(people) + 2
        step = 0

        per_person_transcripts: list[str] = []
        for i, (person, history) in enumerate(per_person_data):
            step += 1
            name = person.get("name", "")
            yield _progress_event(step, total, f"{name}さんの議事録を生成中...")
            person_transcript = await generate_person_transcript(
                plan, person, history
            )
            save_person_transcript(req.session_id, i, person_transcript)
            per_person_transcripts.append(person_transcript)

        # 統合議事録（瞬時処理なので独立ステップにしない）
        merged_transcript_parts = []
        for i, (person, _) in enumerate(per_person_data):
            name = person.get("name", "")
            merged_transcript_parts.append(
                f"# {name}さんのインタビュー議事録\n\n{per_person_transcripts[i]}"
            )
        merged_transcript = "\n\n---\n\n".join(merged_transcript_parts)
        save_transcript(req.session_id, merged_transcript)

        step += 1
        yield _progress_event(step, total, "引用・要点を抽出中...")
        article = await generate_merged_article(plan, per_person_data)
        save_article(req.session_id, article)

        step += 1
        yield _progress_event(step, total, "記事の生成が完了しました")
        yield _done_event(req.session_id)

    return EventSourceResponse(multi_generator())


@router.put("/{session_id}")
async def regenerate_article(session_id: str, req: RegenerateRequest):
    """記事の再生成（SSEで進捗通知）"""
    session = get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    plan = session.get("plan")
    if not plan:
        raise HTTPException(status_code=400, detail="Cannot regenerate")

    people = _extract_people(plan)

    if len(people) <= 1:
        history = session.get("interview_history", [])
        if len(history) < 2:
            raise HTTPException(status_code=400, detail="Cannot regenerate")

        async def single_regen():
            total = 2
            yield _progress_event(1, total, "引用・要点を抽出中...")
            article = await generate_article(plan, history)
            save_article(session_id, article)

            yield _progress_event(2, total, "記事の再生成が完了しました")
            yield _done_event(session_id)

        return EventSourceResponse(single_regen())

    # マルチパーソン
    session = _ensure_interviews(session)
    interviews = session.get("interviews", {})
    per_person_data = []
    for i, person in enumerate(people):
        iv = interviews.get(str(i), {})
        history = iv.get("interview_history", [])
        per_person_data.append((person, history))

    async def multi_regen():
        total = 2
        yield _progress_event(1, total, "引用・要点を抽出中...")
        article = await generate_merged_article(plan, per_person_data)
        save_article(session_id, article)

        yield _progress_event(2, total, "記事の再生成が完了しました")
        yield _done_event(session_id)

    return EventSourceResponse(multi_regen())


@router.get("/{session_id}")
async def get_generation_result(session_id: str):
    """生成結果を取得"""
    session = get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return {
        "session_id": session["id"],
        "transcript": session.get("transcript"),
        "article": session.get("article"),
    }
