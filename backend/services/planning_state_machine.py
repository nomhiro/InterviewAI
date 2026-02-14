"""Phase 1 企画壁打ち: A2UI ステートマシン

5つの決定ポイントを順番に A2UI サーフェスとして提示し、
ユーザーの選択を受け取ってプランを組み立てる。

Steps:
  1. インタビューの目的
  2. 記事の方向性
  3. インタビュイー情報
  4. テーマ設計（LLM でテーマ案生成）
  5. 記事のトーン
"""

from __future__ import annotations

import json
from typing import AsyncIterator

from backend.prompts.planning import get_theme_generation_prompt
from backend.services import a2ui_builder as a2ui
from backend.services.interview_manager import (
    get_session,
    update_planning_state,
    finalize_plan,
)
from backend.services.llm_client import chat_completion_stream

SURFACE_ID = "planning"
TOTAL_STEPS = 5


# ---------------------------------------------------------------------------
# ステップ別サーフェス生成
# ---------------------------------------------------------------------------

def generate_surface(step: int, session: dict) -> list[dict]:
    """指定ステップの A2UI メッセージリストを返す"""
    decisions = session.get("planning_state", {}).get("decisions", {})
    generators = {
        1: _step1_purpose,
        2: _step2_article_direction,
        3: _step3_interviewees,
        4: _step4_themes,
        5: _step5_tone,
    }
    gen = generators.get(step)
    if gen is None:
        raise ValueError(f"Invalid step: {step}")
    return gen(decisions)


def _step_header(step: int, title: str) -> list[dict]:
    """ステッププログレス + タイトルのコンポーネント"""
    return [
        a2ui.text("step-progress", f"Step {step} / {TOTAL_STEPS}", "caption"),
        a2ui.text("step-title", title, "h2"),
        a2ui.divider("step-divider"),
    ]


def _nav_buttons(action_name: str, context: list[dict] | None = None, step: int = 1) -> list[dict]:
    """次へ / 戻るボタン"""
    components = []
    btn_children = []

    if step > 1:
        back_btn = a2ui.button("btn-back", "戻る", "go_back", primary=False)
        components.extend(back_btn if isinstance(back_btn, list) else [back_btn])
        btn_children.append("btn-back")

    next_label = "企画を確定" if step == TOTAL_STEPS else "次へ"
    next_btn = a2ui.button("btn-next", next_label, action_name, context=context, primary=True)
    components.extend(next_btn if isinstance(next_btn, list) else [next_btn])
    btn_children.append("btn-next")

    components.append(a2ui.row("btn-row", btn_children))
    return components


# ----- Step 1: インタビューの目的 -----

def _step1_purpose(decisions: dict) -> list[dict]:
    choices = [
        {"label": "採用広報（エンジニア向け求人訴求）", "value": "recruitment"},
        {"label": "技術紹介（特定技術やプロジェクトの紹介）", "value": "tech"},
        {"label": "カルチャー紹介（チームや働き方の魅力）", "value": "culture"},
        {"label": "拠点紹介（オフィスや地域の特色）", "value": "office"},
        {"label": "その他", "value": "other"},
    ]

    header = _step_header(1, "インタビューの目的を選択してください")
    picker = a2ui.multiple_choice(
        "purpose-picker", "インタビューの目的", choices, "/purpose"
    )
    nav = _nav_buttons(
        "submit_step",
        context=[{"key": "interview_type", "value": a2ui.path("/purpose")}],
        step=1,
    )

    components = header + [picker] + nav
    current = decisions.get("interview_type", "")

    return [
        a2ui.surface_update(SURFACE_ID, [
            a2ui.column("root", [
                "step-progress", "step-title", "step-divider",
                "purpose-picker", "btn-row",
            ]),
        ] + components),
        a2ui.data_model_update(SURFACE_ID, [
            a2ui.dm_string("purpose", current),
        ]),
        a2ui.begin_rendering(SURFACE_ID, "root"),
    ]


# ----- Step 2: 記事の方向性 -----

ARTICLE_DIRECTION_FIELDS = ["article_image", "appeal_points", "target_audience"]
ARTICLE_DIRECTION_LABELS = {
    "article_image": "記事のイメージ（どんな記事を作りたいか）",
    "appeal_points": "訴求ポイント（伝えたいメッセージ）",
    "target_audience": "ターゲット読者",
}


def _step2_article_direction(decisions: dict) -> list[dict]:
    header = _step_header(2, "記事の方向性を入力してください")
    current = decisions.get("article_direction", {})

    components: list[dict] = list(header)
    child_ids = ["step-progress", "step-title", "step-divider"]
    dm_fields: list[dict] = []

    submit_context: list[dict] = []
    for field in ARTICLE_DIRECTION_FIELDS:
        fid = f"field-{field}"
        child_ids.append(fid)
        components.append(
            a2ui.text_field(fid, ARTICLE_DIRECTION_LABELS[field], f"/article_direction/{field}")
        )
        submit_context.append({
            "key": f"article_direction/{field}",
            "value": a2ui.path(f"/article_direction/{field}"),
        })
        dm_fields.append(a2ui.dm_string(field, current.get(field, "")))

    nav = _nav_buttons("submit_step", context=submit_context, step=2)
    components.extend(nav)
    child_ids.append("btn-row")

    return [
        a2ui.surface_update(SURFACE_ID, [
            a2ui.column("root", child_ids),
        ] + components),
        a2ui.data_model_update(SURFACE_ID, [
            a2ui.dm_map("article_direction", dm_fields),
        ]),
        a2ui.begin_rendering(SURFACE_ID, "root"),
    ]


# ----- Step 3: インタビュイー情報（複数人対応） -----

INTERVIEWEE_FIELDS = ["name", "role", "department", "career_summary", "episodes"]
INTERVIEWEE_LABELS = {
    "name": "名前",
    "role": "役職",
    "department": "部署",
    "career_summary": "経歴の概要",
    "episodes": "特徴やエピソード（任意）",
}


def _step3_interviewees(decisions: dict) -> list[dict]:
    # 後方互換: 旧 "interviewee"(単数) → "interviewees"(配列) に移行
    if "interviewee" in decisions and "interviewees" not in decisions:
        decisions["interviewees"] = [decisions["interviewee"]]

    people = decisions.get("interviewees", [{}])  # 最低1人

    header = _step_header(3, "インタビュイーの情報を入力してください")

    # submit_context を先に構築（追加/削除/次へ 全ボタンで共用）
    submit_context: list[dict] = []
    for i in range(len(people)):
        for field in INTERVIEWEE_FIELDS:
            submit_context.append({
                "key": f"interviewees/{i}/{field}",
                "value": a2ui.path(f"/interviewees/{i}/{field}"),
            })
    submit_context.append({"key": "count", "value": a2ui.literal(str(len(people)))})

    # 人ごとに Card 生成（Step 3 section-card パターン踏襲）
    components: list[dict] = list(header)
    child_ids = ["step-progress", "step-title", "step-divider"]
    dm_interviewees: list[dict] = []

    for i, person in enumerate(people):
        card_id = f"person-card-{i}"
        card_col_id = f"person-col-{i}"
        label_id = f"person-label-{i}"

        card_col_children = [label_id]
        card_components: list[dict] = [
            a2ui.text(label_id, f"インタビュイー {i + 1}", "h3"),
        ]

        for field in INTERVIEWEE_FIELDS:
            fid = f"field-{field}-{i}"
            card_col_children.append(fid)
            card_components.append(
                a2ui.text_field(fid, INTERVIEWEE_LABELS[field], f"/interviewees/{i}/{field}")
            )

        # 2人目以降に削除ボタン
        if i > 0:
            rm_id = f"btn-remove-{i}"
            rm_context = list(submit_context) + [
                {"key": "remove_index", "value": a2ui.literal(str(i))}
            ]
            rm_btn = a2ui.button(rm_id, "この人を削除", "remove_interviewee",
                                 context=rm_context, primary=False)
            card_components.extend(rm_btn if isinstance(rm_btn, list) else [rm_btn])
            card_col_children.append(rm_id)

        components.extend(card_components)
        components.append(a2ui.column(card_col_id, card_col_children))
        components.append(a2ui.card(card_id, card_col_id))
        child_ids.append(card_id)

        dm_interviewees.append(a2ui.dm_map(str(i), [
            a2ui.dm_string(field, person.get(field, ""))
            for field in INTERVIEWEE_FIELDS
        ]))

    # 追加ボタン
    add_btn = a2ui.button("btn-add-person", "＋ インタビュイーを追加",
                          "add_interviewee", context=submit_context, primary=False)
    components.extend(add_btn if isinstance(add_btn, list) else [add_btn])
    child_ids.append("btn-add-person")

    # ナビボタン（次へ / 戻る）
    nav = _nav_buttons("submit_step", context=submit_context, step=3)
    components.extend(nav)
    child_ids.append("btn-row")

    return [
        a2ui.surface_update(SURFACE_ID, [
            a2ui.column("root", child_ids),
        ] + components),
        a2ui.data_model_update(SURFACE_ID, [
            a2ui.dm_map("interviewees", dm_interviewees),
        ]),
        a2ui.begin_rendering(SURFACE_ID, "root"),
    ]


# ----- Step 4: テーマ設計 -----

def _step4_themes(decisions: dict) -> list[dict]:
    """テーマ設計サーフェス（LLM生成後に呼ばれる）"""
    sections = decisions.get("sections", [])
    header = _step_header(4, "テーマ設計を確認・編集してください")

    components: list[dict] = list(header)
    child_ids = ["step-progress", "step-title", "step-divider"]
    dm_sections: list[dict] = []

    for i, sec in enumerate(sections):
        card_id = f"section-card-{i}"
        card_col_id = f"section-col-{i}"
        theme_id = f"section-theme-{i}"

        card_col_children = [theme_id]
        card_components = [
            a2ui.text_field(theme_id, f"セクション{i+1} テーマ", f"/sections/{i}/theme"),
        ]

        for j, q in enumerate(sec.get("questions", [])):
            qid = f"section-{i}-q-{j}"
            card_col_children.append(qid)
            card_components.append(
                a2ui.text_field(qid, f"質問{j+1}", f"/sections/{i}/questions/{j}")
            )

        components.extend(card_components)
        components.append(a2ui.column(card_col_id, card_col_children))
        components.append(a2ui.card(card_id, card_col_id))
        child_ids.append(card_id)

        dm_questions = [
            a2ui.dm_string(str(j), q)
            for j, q in enumerate(sec.get("questions", []))
        ]
        dm_sections.append(a2ui.dm_map(str(i), [
            a2ui.dm_string("theme", sec.get("theme", "")),
            a2ui.dm_map("questions", dm_questions),
        ]))

    nav = _nav_buttons("submit_step", step=4)
    components.extend(nav)
    child_ids.append("btn-row")

    return [
        a2ui.surface_update(SURFACE_ID, [
            a2ui.column("root", child_ids),
        ] + components),
        a2ui.data_model_update(SURFACE_ID, [
            a2ui.dm_map("sections", dm_sections),
        ]),
        a2ui.begin_rendering(SURFACE_ID, "root"),
    ]


# ----- Step 5: 記事のトーン -----

def _step5_tone(decisions: dict) -> list[dict]:
    choices = [
        {"label": "カジュアル（会話調、親しみやすい）", "value": "casual"},
        {"label": "フォーマル（丁寧語中心、落ち着いた）", "value": "formal"},
        {"label": "技術寄り（専門用語OK、深い議論）", "value": "technical"},
    ]

    header = _step_header(5, "記事のトーンを選択してください")
    picker = a2ui.multiple_choice("tone-picker", "記事のトーン", choices, "/tone")
    nav = _nav_buttons(
        "submit_step",
        context=[{"key": "tone", "value": a2ui.path("/tone")}],
        step=5,
    )

    components = header + [picker] + nav
    current = decisions.get("tone", "")

    return [
        a2ui.surface_update(SURFACE_ID, [
            a2ui.column("root", [
                "step-progress", "step-title", "step-divider",
                "tone-picker", "btn-row",
            ]),
        ] + components),
        a2ui.data_model_update(SURFACE_ID, [
            a2ui.dm_string("tone", current),
        ]),
        a2ui.begin_rendering(SURFACE_ID, "root"),
    ]


# ---------------------------------------------------------------------------
# アクション処理
# ---------------------------------------------------------------------------

async def process_action(
    session_id: str, action_name: str, context: dict
) -> tuple[int, list[dict]]:
    """ユーザーアクションを処理し、次ステップのサーフェスを返す

    Returns:
        (next_step, a2ui_messages)
    """
    session = get_session(session_id)
    if session is None:
        raise ValueError(f"Session {session_id} not found")

    state = session.get("planning_state", {"current_step": 1, "decisions": {}})
    current_step = state["current_step"]
    decisions = state["decisions"]

    # 戻るアクション
    if action_name == "go_back" and current_step > 1:
        prev_step = current_step - 1
        update_planning_state(session_id, prev_step, decisions)
        session = get_session(session_id)
        return prev_step, generate_surface(prev_step, session)

    # Step 3 内アクション: インタビュイー追加/削除（同じステップで再描画）
    if current_step == 3 and action_name in ("add_interviewee", "remove_interviewee"):
        count = int(context.get("count", "1"))
        people = []
        for i in range(count):
            people.append({
                field: context.get(f"interviewees/{i}/{field}", "")
                for field in INTERVIEWEE_FIELDS
            })
        if action_name == "add_interviewee":
            people.append({})
        else:
            idx = int(context.get("remove_index", "-1"))
            if 0 < idx < len(people):
                people.pop(idx)
        decisions["interviewees"] = people
        update_planning_state(session_id, current_step, decisions)
        session = get_session(session_id)
        return current_step, generate_surface(current_step, session)

    # 各ステップのデータ保存
    if current_step == 1:
        decisions["interview_type"] = context.get("interview_type", "")
    elif current_step == 2:
        decisions["article_direction"] = {
            field: context.get(f"article_direction/{field}", "")
            for field in ARTICLE_DIRECTION_FIELDS
        }
    elif current_step == 3:
        count = int(context.get("count", "1"))
        decisions["interviewees"] = [
            {field: context.get(f"interviewees/{i}/{field}", "")
             for field in INTERVIEWEE_FIELDS}
            for i in range(count)
        ]
    elif current_step == 4:
        # テーマ設計はcontextからではなくdataModelから取得済み
        # contextが空の場合はdecisionsのsectionsをそのまま維持
        if context.get("sections"):
            decisions["sections"] = context["sections"]
    elif current_step == 5:
        decisions["tone"] = context.get("tone", "")
        # 最終ステップ → finalize
        plan = build_plan_from_decisions(decisions)
        finalize_plan(session_id, plan)
        return TOTAL_STEPS + 1, []  # 完了

    next_step = current_step + 1
    update_planning_state(session_id, next_step, decisions)

    # Step 4 に進む場合: LLM でテーマ案を生成
    if next_step == 4 and not decisions.get("sections"):
        sections = await _generate_themes_with_llm(decisions)
        decisions["sections"] = sections
        update_planning_state(session_id, next_step, decisions)

    session = get_session(session_id)
    return next_step, generate_surface(next_step, session)


async def _generate_themes_with_llm(decisions: dict) -> list[dict]:
    """LLM を使ってテーマ案を生成する"""
    purpose = decisions.get("interview_type", "")
    interviewees = decisions.get("interviewees", [decisions.get("interviewee", {})])
    article_direction = decisions.get("article_direction", {})
    prompt = get_theme_generation_prompt(purpose, interviewees, article_direction)

    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": "テーマ案をJSON配列で生成してください。"},
    ]

    full_response = ""
    async for chunk in chat_completion_stream(messages):
        full_response += chunk

    # JSON 部分を抽出
    try:
        # ```json ... ``` で囲まれている場合
        if "```json" in full_response:
            json_str = full_response.split("```json")[1].split("```")[0].strip()
        elif "```" in full_response:
            json_str = full_response.split("```")[1].split("```")[0].strip()
        else:
            json_str = full_response.strip()
        sections = json.loads(json_str)
    except (json.JSONDecodeError, IndexError):
        # フォールバック: デフォルトテーマ
        sections = [
            {
                "theme": "入社のきっかけとキャリア",
                "questions": ["転職のきっかけは？", "KTCを選んだ決め手は？"],
                "follow_up_hints": ["前職との比較を具体例で引き出す"],
            },
            {
                "theme": "現在の業務と技術的チャレンジ",
                "questions": ["今のチームでの役割は？", "最近取り組んだ技術的課題は？"],
                "follow_up_hints": ["具体的なプロジェクト名や技術名を聞く"],
            },
            {
                "theme": "チーム文化と働き方",
                "questions": ["チームの雰囲気は？", "働き方で気に入っている点は？"],
                "follow_up_hints": ["他社との違いを言語化してもらう"],
            },
            {
                "theme": "今後の展望",
                "questions": ["今後やりたいことは？", "チームとしての目標は？"],
                "follow_up_hints": ["個人とチーム両方の視点で聞く"],
            },
        ]
    return sections


# ---------------------------------------------------------------------------
# プラン組み立て
# ---------------------------------------------------------------------------

TONE_LABELS = {
    "casual": "カジュアル・会話体",
    "formal": "フォーマル・丁寧語",
    "technical": "技術寄り・専門的",
}

PURPOSE_LABELS = {
    "recruitment": "採用広報",
    "tech": "技術紹介",
    "culture": "カルチャー紹介",
    "office": "拠点紹介",
    "other": "その他",
}


def build_plan_from_decisions(decisions: dict) -> dict:
    """全ステップの決定からplan.json形式を組み立てる"""
    interviewees = decisions.get("interviewees", [decisions.get("interviewee", {})])
    sections = decisions.get("sections", [])
    article_direction = decisions.get("article_direction", {})

    people = [
        {
            "name": p.get("name", ""),
            "role": p.get("role", ""),
            "department": p.get("department", ""),
            "career_summary": p.get("career_summary", ""),
        }
        for p in interviewees
    ]

    return {
        "interview_type": PURPOSE_LABELS.get(
            decisions.get("interview_type", ""), decisions.get("interview_type", "")
        ),
        "article_direction": {
            "article_image": article_direction.get("article_image", ""),
            "appeal_points": article_direction.get("appeal_points", ""),
            "target_audience": article_direction.get("target_audience", ""),
        },
        "interviewee": {
            "people": people,
        },
        "sections": [
            {
                "theme": s.get("theme", ""),
                "questions": s.get("questions", []),
                "follow_up_hints": s.get("follow_up_hints", []),
            }
            for s in sections
        ],
        "tone": TONE_LABELS.get(
            decisions.get("tone", ""), decisions.get("tone", "")
        ),
        "article_style": "wantedly",
    }
