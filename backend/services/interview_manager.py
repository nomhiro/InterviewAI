"""インタビューセッション管理

セッションの作成・取得・保存を管理する。
データは data/sessions/<session_id>/ にJSON形式で保存。
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Literal

from backend.config import DATA_DIR

SessionPhase = Literal["planning", "interview", "completed"]
PersonInterviewStatus = Literal["not_started", "in_progress", "completed"]


def _extract_people(plan: dict) -> list[dict]:
    """plan の interviewee フィールドから people リストを取得（後方互換あり）"""
    interviewee_data = plan.get("interviewee", {})
    return interviewee_data.get("people", [interviewee_data])


def generate_session_title(plan: dict) -> str:
    """確定済みプランからセッションタイトルを自動生成する"""
    interview_type = plan.get("interview_type", "")
    people = _extract_people(plan)
    names = "・".join(p.get("name", "?") for p in people if p.get("name"))
    sections = plan.get("sections", [])
    first_theme = sections[0].get("theme", "") if sections else ""
    short_theme = first_theme.split("：")[0].split("（")[0].split("(")[0].strip()
    title = f"【{interview_type}】{names}｜{short_theme}"
    if len(title) > 40:
        title = title[:39] + "…"
    return title


def _session_dir(session_id: str) -> Path:
    return DATA_DIR / session_id


def create_session() -> dict:
    """新規セッションを作成し、IDを返す"""
    session_id = uuid.uuid4().hex[:12]
    d = _session_dir(session_id)
    d.mkdir(parents=True, exist_ok=True)

    session = {
        "id": session_id,
        "title": None,
        "phase": "planning",
        "created_at": datetime.now().isoformat(),
        "planning_history": [],
        "planning_state": {"current_step": 1, "decisions": {}},
        "plan": None,
        "interview_history": [],
        "transcript": None,
        "article": None,
    }
    _save_session(session_id, session)
    return session


def get_session(session_id: str) -> dict | None:
    """セッションを取得する"""
    path = _session_dir(session_id) / "session.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _save_session(session_id: str, session: dict) -> None:
    """セッションデータを保存する"""
    d = _session_dir(session_id)
    d.mkdir(parents=True, exist_ok=True)
    (d / "session.json").write_text(
        json.dumps(session, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def add_planning_message(session_id: str, role: str, content: str) -> dict:
    """企画壁打ちのチャット履歴にメッセージを追加する"""
    session = get_session(session_id)
    if session is None:
        raise ValueError(f"Session {session_id} not found")
    session["planning_history"].append({"role": role, "content": content})
    _save_session(session_id, session)
    return session


def get_planning_state(session_id: str) -> dict:
    """企画ステートマシンの状態を取得する"""
    session = get_session(session_id)
    if session is None:
        raise ValueError(f"Session {session_id} not found")
    return session.get("planning_state", {"current_step": 1, "decisions": {}})


def update_planning_state(
    session_id: str, step: int, decisions: dict
) -> dict:
    """企画ステートマシンの状態を更新する"""
    session = get_session(session_id)
    if session is None:
        raise ValueError(f"Session {session_id} not found")
    session["planning_state"] = {"current_step": step, "decisions": decisions}
    _save_session(session_id, session)
    return session


def finalize_plan(session_id: str, plan: dict) -> dict:
    """企画を確定し、plan.jsonを保存する"""
    session = get_session(session_id)
    if session is None:
        raise ValueError(f"Session {session_id} not found")
    session["plan"] = plan
    session["title"] = generate_session_title(plan)
    session["phase"] = "interview"

    # per-person interviews 構造を初期化
    people = _extract_people(plan)
    session["interviews"] = {
        str(i): {
            "person_index": i,
            "status": "not_started",
            "interview_history": [],
            "transcript": None,
        }
        for i in range(len(people))
    }
    session["current_person_index"] = None

    _save_session(session_id, session)

    plan_path = _session_dir(session_id) / "plan.json"
    plan_path.write_text(
        json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return session


def start_interview(session_id: str) -> dict:
    """インタビューフェーズを開始する"""
    session = get_session(session_id)
    if session is None:
        raise ValueError(f"Session {session_id} not found")
    if session["plan"] is None:
        raise ValueError("Plan not finalized yet")
    session["phase"] = "interview"
    session["interview_history"] = []
    _save_session(session_id, session)
    return session


def add_interview_message(session_id: str, role: str, content: str) -> dict:
    """インタビューのチャット履歴にメッセージを追加する"""
    session = get_session(session_id)
    if session is None:
        raise ValueError(f"Session {session_id} not found")
    session["interview_history"].append({"role": role, "content": content})
    _save_session(session_id, session)
    return session


def save_transcript(session_id: str, transcript: str) -> None:
    """議事録を保存する"""
    session = get_session(session_id)
    if session is None:
        raise ValueError(f"Session {session_id} not found")
    session["transcript"] = transcript
    _save_session(session_id, session)

    md_path = _session_dir(session_id) / "transcript.md"
    md_path.write_text(transcript, encoding="utf-8")


def save_article(session_id: str, article: str) -> None:
    """記事を保存する"""
    session = get_session(session_id)
    if session is None:
        raise ValueError(f"Session {session_id} not found")
    session["article"] = article
    session["phase"] = "completed"
    _save_session(session_id, session)

    md_path = _session_dir(session_id) / "article.md"
    md_path.write_text(article, encoding="utf-8")


# ---------------------------------------------------------------------------
# Per-person interview management (multi-person support)
# ---------------------------------------------------------------------------


def _ensure_interviews(session: dict) -> dict:
    """interviews 構造がないセッションに遅延生成する（後方互換）"""
    if "interviews" in session:
        return session
    plan = session.get("plan")
    if plan is None:
        return session
    people = _extract_people(plan)
    existing_history = session.get("interview_history", [])
    if len(people) == 1:
        has_history = len(existing_history) > 0
        session["interviews"] = {
            "0": {
                "person_index": 0,
                "status": "completed" if has_history else "not_started",
                "interview_history": existing_history,
                "transcript": session.get("transcript"),
            }
        }
    else:
        session["interviews"] = {
            str(i): {
                "person_index": i,
                "status": "not_started",
                "interview_history": [],
                "transcript": None,
            }
            for i in range(len(people))
        }
    session.setdefault("current_person_index", None)
    return session


def start_person_interview(session_id: str, person_index: int) -> dict:
    """特定の人物のインタビューを開始する"""
    session = get_session(session_id)
    if session is None:
        raise ValueError(f"Session {session_id} not found")
    if session["plan"] is None:
        raise ValueError("Plan not finalized yet")
    session = _ensure_interviews(session)
    key = str(person_index)
    if key not in session["interviews"]:
        raise ValueError(f"Person index {person_index} out of range")
    session["interviews"][key]["status"] = "in_progress"
    session["interviews"][key]["interview_history"] = []
    session["current_person_index"] = person_index
    session["phase"] = "interview"
    _save_session(session_id, session)
    return session


def add_person_interview_message(
    session_id: str, person_index: int, role: str, content: str
) -> dict:
    """特定の人物のインタビュー履歴にメッセージを追加する"""
    session = get_session(session_id)
    if session is None:
        raise ValueError(f"Session {session_id} not found")
    session = _ensure_interviews(session)
    key = str(person_index)
    session["interviews"][key]["interview_history"].append(
        {"role": role, "content": content}
    )
    # 1人の場合はフラットフィールドにもミラー（後方互換）
    people = _extract_people(session["plan"])
    if len(people) == 1:
        session["interview_history"].append({"role": role, "content": content})
    _save_session(session_id, session)
    return session


def end_person_interview(session_id: str, person_index: int) -> dict:
    """特定の人物のインタビューを完了にする"""
    session = get_session(session_id)
    if session is None:
        raise ValueError(f"Session {session_id} not found")
    session = _ensure_interviews(session)
    key = str(person_index)
    session["interviews"][key]["status"] = "completed"
    session["current_person_index"] = None
    _save_session(session_id, session)
    return session


def get_person_interview_history(session_id: str, person_index: int) -> list[dict]:
    """特定の人物のインタビュー履歴を取得する"""
    session = get_session(session_id)
    if session is None:
        raise ValueError(f"Session {session_id} not found")
    session = _ensure_interviews(session)
    key = str(person_index)
    return session["interviews"][key]["interview_history"]


def all_interviews_completed(session_id: str) -> bool:
    """全員のインタビューが完了しているかチェック"""
    session = get_session(session_id)
    if session is None:
        return False
    session = _ensure_interviews(session)
    interviews = session.get("interviews", {})
    return all(iv["status"] == "completed" for iv in interviews.values())


def save_person_transcript(
    session_id: str, person_index: int, transcript: str
) -> None:
    """特定の人物の議事録を保存する"""
    session = get_session(session_id)
    if session is None:
        raise ValueError(f"Session {session_id} not found")
    session = _ensure_interviews(session)
    key = str(person_index)
    session["interviews"][key]["transcript"] = transcript
    _save_session(session_id, session)

    md_path = _session_dir(session_id) / f"transcript_person{person_index}.md"
    md_path.write_text(transcript, encoding="utf-8")


def list_sessions() -> list[dict]:
    """全セッションの一覧を返す"""
    if not DATA_DIR.exists():
        return []
    sessions = []
    for d in sorted(DATA_DIR.iterdir(), reverse=True):
        if d.is_dir() and (d / "session.json").exists():
            try:
                s = json.loads((d / "session.json").read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            sessions.append(
                {
                    "id": s["id"],
                    "title": s.get("title"),
                    "phase": s["phase"],
                    "created_at": s["created_at"],
                    "has_plan": s.get("plan") is not None,
                    "has_article": s.get("article") is not None,
                }
            )
    return sessions
