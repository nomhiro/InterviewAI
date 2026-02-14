"""Phase 2: インタビュー実行 API"""

from __future__ import annotations

import json
import logging

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from backend.prompts.interview import (
    build_interview_system_prompt,
    build_individual_interview_prompt,
    _extract_people,
)
from backend.services.interview_manager import (
    get_session,
    start_interview,
    add_interview_message,
    start_person_interview,
    add_person_interview_message,
    end_person_interview,
    all_interviews_completed,
    _ensure_interviews,
    _save_session,
)
from backend.services.llm_client import (
    chat_completion,
    chat_completion_stream,
    classify_topics,
)
router = APIRouter()
logger = logging.getLogger(__name__)


class InterviewStartRequest(BaseModel):
    session_id: str
    person_index: int = 0


class InterviewChatRequest(BaseModel):
    session_id: str
    message: str
    person_index: int = 0


class InterviewEndRequest(BaseModel):
    session_id: str
    person_index: int = 0


def _plan_sections_summary(plan: dict) -> list[dict]:
    """plan.sections から軽量なサマリーを返す（フロントエンド用）"""
    return [
        {
            "theme": s.get("theme", ""),
            "question_count": len(s.get("questions", [])),
            "duration_min": s.get("duration_min", 10),
        }
        for s in plan.get("sections", [])
    ]


def _initial_mindmap_data(plan: dict) -> dict:
    """インタビュー開始時の初期マインドマップデータ"""
    sections = plan.get("sections", [])
    return {
        "current_section": 1,
        "explored_topics": [
            {
                "section": sections[0]["theme"] if sections else "",
                "topics": [],
            }
        ],
        "active_topic": "",
        "completed_sections": [],
        "progress_percent": 0,
    }



def _normalize_subtopic(s) -> dict:
    """サブトピックを {short, full} 形式に正規化（旧str形式にも対応）"""
    if isinstance(s, str):
        return {"short": s, "full": s}
    return {"short": s.get("short", ""), "full": s.get("full", s.get("short", ""))}


def _merge_subtopics(old_subs: list, new_subs: list) -> list:
    """新旧サブトピックをマージ（str / dict 両対応）"""
    seen: dict[str, dict] = {}
    for s in old_subs + new_subs:
        n = _normalize_subtopic(s)
        seen[n["short"]] = n  # 新しい方で上書き
    return list(seen.values())


def _merge_mindmap_data(old: dict, new: dict) -> dict:
    """新旧マインドマップデータをマージ（完了セクションのサブトピック保持）"""
    if not old:
        return new

    merged = {
        "current_section": new.get("current_section", old.get("current_section", 1)),
        "active_topic": new.get("active_topic", ""),
        "completed_sections": sorted(set(
            old.get("completed_sections", []) + new.get("completed_sections", [])
        )),
        "progress_percent": max(
            old.get("progress_percent", 0), new.get("progress_percent", 0)
        ),
    }

    old_secs = {et["section"]: et for et in old.get("explored_topics", [])}
    new_secs = {et["section"]: et for et in new.get("explored_topics", [])}
    all_names = list(dict.fromkeys(list(old_secs) + list(new_secs)))

    merged_topics = []
    for name in all_names:
        o, n = old_secs.get(name), new_secs.get(name)
        if o and not n:
            merged_topics.append(o)
        elif n and not o:
            merged_topics.append(n)
        else:
            # 両方にある → トピックレベルでマージ
            topic_map: dict[str, dict] = {}
            for t in (o or {}).get("topics", []):
                topic_map[t["name"]] = {
                    "full_name": t.get("full_name", t["name"]),
                    "subtopics": t.get("subtopics", []),
                }
            for t in (n or {}).get("topics", []):
                existing = topic_map.get(t["name"], {
                    "full_name": t["name"], "subtopics": [],
                })
                full_name = t.get("full_name", existing["full_name"])
                old_subs = existing["subtopics"]
                new_subs = t.get("subtopics", [])
                merged_subs = _merge_subtopics(old_subs, new_subs)
                topic_map[t["name"]] = {
                    "full_name": full_name,
                    "subtopics": merged_subs,
                }
            merged_topics.append({
                "section": name,
                "topics": [
                    {"name": k, "full_name": v["full_name"], "subtopics": v["subtopics"]}
                    for k, v in topic_map.items()
                ],
            })

    merged["explored_topics"] = merged_topics
    return merged


def _get_accumulated_mindmap(session: dict, person_index: int) -> dict:
    """セッションから蓄積済みマインドマップデータを取得"""
    session = _ensure_interviews(session)
    iv = session.get("interviews", {}).get(str(person_index), {})
    return iv.get("accumulated_mindmap", session.get("accumulated_mindmap", {}))


def _save_accumulated_mindmap(
    session_id: str, session: dict, person_index: int, data: dict,
) -> None:
    """蓄積済みマインドマップデータをセッションに保存"""
    session = _ensure_interviews(session)
    key = str(person_index)
    if key in session["interviews"]:
        session["interviews"][key]["accumulated_mindmap"] = data
    session["accumulated_mindmap"] = data
    _save_session(session_id, session)


def _is_multi_person(plan: dict) -> bool:
    """2人以上のインタビュイーがいるか判定"""
    people = _extract_people(plan)
    return len(people) > 1


def _build_system_prompt(plan: dict, person_index: int) -> str:
    """シングル/マルチに応じてシステムプロンプトを選択"""
    if _is_multi_person(plan):
        return build_individual_interview_prompt(plan, person_index)
    return build_interview_system_prompt(plan)


@router.post("/start")
async def start_interview_session(req: InterviewStartRequest):
    """インタビューセッションを開始する"""
    session = get_session(req.session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.get("plan") is None:
        raise HTTPException(status_code=400, detail="Plan not finalized yet")

    plan = session["plan"]
    multi = _is_multi_person(plan)

    if multi:
        updated = start_person_interview(req.session_id, req.person_index)
    else:
        updated = start_interview(req.session_id)

    # AIの最初のメッセージを生成
    system_prompt = _build_system_prompt(plan, req.person_index)
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": "インタビューを開始してください。"},
    ]

    full_response = await chat_completion(messages)

    if multi:
        add_person_interview_message(
            req.session_id, req.person_index, "assistant", full_response
        )
    else:
        add_interview_message(req.session_id, "assistant", full_response)

    # 最初のメッセージ後のトピック分類
    history = [{"role": "assistant", "content": full_response}]
    try:
        mindmap_data = await classify_topics(plan.get("sections", []), history)
    except Exception:
        logger.exception("Topic classification failed on start")
        mindmap_data = _initial_mindmap_data(plan)

    # 蓄積マインドマップに保存（初回なのでそのまま）
    session = get_session(req.session_id)
    if session:
        _save_accumulated_mindmap(req.session_id, session, req.person_index, mindmap_data)

    return {
        "session_id": req.session_id,
        "person_index": req.person_index,
        "first_message": full_response,
        "plan_sections": _plan_sections_summary(plan),
        "mindmap_data": mindmap_data,
    }


@router.post("/chat")
async def interview_chat(req: InterviewChatRequest):
    """インタビューチャット（SSEストリーミング + マインドマップメタデータ）"""
    session = get_session(req.session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.get("plan") is None:
        raise HTTPException(status_code=400, detail="Plan not finalized yet")

    plan = session["plan"]
    multi = _is_multi_person(plan)

    if multi:
        add_person_interview_message(
            req.session_id, req.person_index, "user", req.message
        )
        session = _ensure_interviews(session)
        history = session["interviews"][str(req.person_index)]["interview_history"]
    else:
        add_interview_message(req.session_id, "user", req.message)
        history = session["interview_history"]

    system_prompt = _build_system_prompt(plan, req.person_index)
    messages = [{"role": "system", "content": system_prompt}]
    messages.extend(
        {"role": m["role"], "content": m["content"]} for m in history
    )
    messages.append({"role": "user", "content": req.message})

    async def event_generator():
        full_response = ""
        async for chunk in chat_completion_stream(messages):
            full_response += chunk
            yield {
                "event": "message",
                "data": json.dumps({"content": chunk}, ensure_ascii=False),
            }

        if multi:
            add_person_interview_message(
                req.session_id, req.person_index, "assistant", full_response
            )
        else:
            add_interview_message(req.session_id, "assistant", full_response)

        yield {
            "event": "done",
            "data": json.dumps(
                {"full_content": full_response}, ensure_ascii=False
            ),
        }

        # マインドマップ用トピック分類（done後に非同期実行）
        try:
            updated_session = get_session(req.session_id)
            if multi:
                updated_session = _ensure_interviews(updated_session)
                person_history = updated_session["interviews"][
                    str(req.person_index)
                ]["interview_history"]
            else:
                person_history = updated_session.get("interview_history", [])
            raw_mindmap = await classify_topics(
                plan.get("sections", []), person_history
            )

            # 蓄積データとマージ
            accumulated = _get_accumulated_mindmap(updated_session, req.person_index)
            mindmap_data = _merge_mindmap_data(accumulated, raw_mindmap)

            # 蓄積データを更新保存
            updated_session = get_session(req.session_id)
            if updated_session:
                _save_accumulated_mindmap(
                    req.session_id, updated_session, req.person_index, mindmap_data
                )

            yield {
                "event": "mindmap",
                "data": json.dumps(mindmap_data, ensure_ascii=False),
            }
        except Exception:
            logger.exception("Topic classification failed in chat")

    return EventSourceResponse(event_generator())


@router.post("/end")
async def end_interview(req: InterviewEndRequest):
    """インタビューを終了する"""
    session = get_session(req.session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    plan = session.get("plan")
    multi = plan and _is_multi_person(plan)

    if multi:
        end_person_interview(req.session_id, req.person_index)
        is_all_completed = all_interviews_completed(req.session_id)
        session = _ensure_interviews(session)
        msg_count = len(
            session["interviews"][str(req.person_index)]["interview_history"]
        )
    else:
        is_all_completed = True
        msg_count = len(session.get("interview_history", []))

    return {
        "session_id": session["id"],
        "person_index": req.person_index,
        "message_count": msg_count,
        "all_completed": is_all_completed,
    }


@router.get("/{session_id}/hub")
async def get_interview_hub(session_id: str):
    """インタビューHUB情報を返す（マルチパーソン用）"""
    session = get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    plan = session.get("plan")
    if plan is None:
        raise HTTPException(status_code=400, detail="Plan not finalized")

    people = _extract_people(plan)
    session = _ensure_interviews(session)
    interviews = session.get("interviews", {})

    people_status = []
    for i, person in enumerate(people):
        iv = interviews.get(str(i), {})
        people_status.append(
            {
                "index": i,
                "name": person.get("name", ""),
                "department": person.get("department", ""),
                "role": person.get("role", ""),
                "status": iv.get("status", "not_started"),
                "message_count": len(iv.get("interview_history", [])),
            }
        )

    return {
        "session_id": session_id,
        "people": people_status,
        "all_completed": all(
            p["status"] == "completed" for p in people_status
        ),
        "current_person_index": session.get("current_person_index"),
        "phase": session.get("phase", "interview"),
        "has_article": session.get("article") is not None,
    }


@router.get("/{session_id}/progress")
async def get_interview_progress(
    session_id: str,
    person_index: int = Query(0, alias="person_index"),
):
    """現在のインタビュー進捗（マインドマップデータ）を取得（リロード復元用）"""
    session = get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    plan = session.get("plan")
    multi = plan and _is_multi_person(plan)

    if multi:
        session = _ensure_interviews(session)
        iv = session["interviews"].get(str(person_index), {})
        history = iv.get("interview_history", [])
    else:
        history = session.get("interview_history", [])

    if not plan or not history:
        return {
            "plan_sections": _plan_sections_summary(plan) if plan else [],
            "mindmap_data": _initial_mindmap_data(plan) if plan else {},
        }

    try:
        raw_mindmap = await classify_topics(plan.get("sections", []), history)

        # 蓄積データとマージ
        accumulated = _get_accumulated_mindmap(session, person_index)
        mindmap_data = _merge_mindmap_data(accumulated, raw_mindmap)

        # 蓄積データを更新保存
        session = get_session(session_id)
        if session:
            _save_accumulated_mindmap(session_id, session, person_index, mindmap_data)
    except Exception:
        logger.exception("Topic classification failed on progress")
        # フォールバック: 蓄積データがあればそれを使う
        accumulated = _get_accumulated_mindmap(session, person_index)
        mindmap_data = accumulated if accumulated else _initial_mindmap_data(plan)

    return {
        "plan_sections": _plan_sections_summary(plan),
        "mindmap_data": mindmap_data,
    }


@router.get("/{session_id}")
async def get_interview_session(session_id: str):
    """インタビューセッション情報を取得"""
    session = get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    session = _ensure_interviews(session)

    return {
        "session_id": session["id"],
        "phase": session["phase"],
        "plan": session.get("plan"),
        "interview_history": session.get("interview_history", []),
        "interviews": session.get("interviews", {}),
        "current_person_index": session.get("current_person_index"),
    }
