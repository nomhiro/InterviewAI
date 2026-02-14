"""記事・議事録生成ロジック

チャット履歴からの議事録生成と、2パスでのWantedly風記事生成を行う。
複数人の個別インタビューをマージした記事生成にも対応。
"""

from __future__ import annotations

import json
import re

from backend.prompts.generation import (
    get_transcript_prompt,
    get_article_pass1_prompt,
    get_article_pass2_prompt,
    get_person_transcript_prompt,
    get_merged_article_pass1_prompt,
    get_merged_article_pass2_prompt,
)
from backend.references.style_templates import get_style_example_markdown
from backend.services.llm_client import chat_completion


def _strip_code_fence(text: str) -> str:
    """LLM出力から ```markdown ... ``` のコードフェンスを除去する"""
    s = text.strip()
    s = re.sub(r"^```(?:markdown)?\s*\n?", "", s, count=1)
    s = re.sub(r"\n?```\s*$", "", s)
    return s.strip()


def _format_chat_history(history: list[dict]) -> str:
    """チャット履歴を読みやすいテキスト形式に変換する"""
    lines = []
    for msg in history:
        role_label = "インタビュアー" if msg["role"] == "assistant" else "インタビュイー"
        lines.append(f"{role_label}: {msg['content']}")
    return "\n\n".join(lines)


def _format_named_chat_history(person_name: str, history: list[dict]) -> str:
    """チャット履歴を人物名付きで変換する（マージ記事用）"""
    lines = []
    for msg in history:
        role_label = "インタビュアー" if msg["role"] == "assistant" else person_name
        lines.append(f"{role_label}: {msg['content']}")
    return "\n\n".join(lines)


async def generate_transcript(plan: dict, history: list[dict]) -> str:
    """チャット履歴から議事録を生成する"""
    system_prompt = get_transcript_prompt(plan)
    chat_text = _format_chat_history(history)

    messages = [
        {"role": "system", "content": system_prompt},
        {
            "role": "user",
            "content": f"以下のインタビュー記録から議事録を作成してください。\n\n{chat_text}",
        },
    ]
    result = await chat_completion(messages, temperature=0.3, max_completion_tokens=4096)
    return _strip_code_fence(result)


async def generate_article(plan: dict, history: list[dict]) -> str:
    """2パス方式でWantedly風記事を生成する"""
    chat_text = _format_chat_history(history)
    style_example = get_style_example_markdown()

    # Pass 1: 引用・要点抽出
    pass1_messages = [
        {"role": "system", "content": get_article_pass1_prompt(plan)},
        {
            "role": "user",
            "content": f"以下のインタビュー記録から記事素材を抽出してください。\n\n{chat_text}",
        },
    ]
    pass1_result = await chat_completion(pass1_messages, temperature=0.3, max_completion_tokens=4096)

    # Pass 2: 記事構成
    pass2_system = get_article_pass2_prompt(pass1_result, plan)
    pass2_messages = [
        {"role": "system", "content": pass2_system},
        {
            "role": "user",
            "content": (
                f"以下の素材と記録をもとに、Wantedly風の直接話法Q&Aインタビュー記事をMarkdown形式で作成してください。\n\n"
                f"## 参考スタイル例\n{style_example}\n\n"
                f"## インタビュー記録\n{chat_text}"
            ),
        },
    ]
    result = await chat_completion(pass2_messages, temperature=0.5, max_completion_tokens=8192)
    return _strip_code_fence(result)


# ---------------------------------------------------------------------------
# マルチパーソン（複数人インタビューのマージ）
# ---------------------------------------------------------------------------


async def generate_person_transcript(
    plan: dict, person: dict, history: list[dict]
) -> str:
    """個人別の議事録を生成する"""
    system_prompt = get_person_transcript_prompt(plan, person)
    chat_text = _format_chat_history(history)
    name = person.get("name", "")

    messages = [
        {"role": "system", "content": system_prompt},
        {
            "role": "user",
            "content": f"以下の{name}さんのインタビュー記録から議事録を作成してください。\n\n{chat_text}",
        },
    ]
    result = await chat_completion(messages, temperature=0.3, max_completion_tokens=4096)
    return _strip_code_fence(result)


async def generate_merged_article(
    plan: dict, per_person_histories: list[tuple[dict, list[dict]]]
) -> str:
    """複数人の個別インタビューを1つのWantedly風記事にマージ生成する

    Args:
        plan: プラン情報
        per_person_histories: [(person_dict, history_list), ...] のリスト
    """
    people = [ph[0] for ph in per_person_histories]
    style_example = get_style_example_markdown()

    # 各人物のチャットテキストを人物名付きで整形
    all_chat_sections = []
    for person, history in per_person_histories:
        name = person.get("name", "ゲスト")
        formatted = _format_named_chat_history(name, history)
        all_chat_sections.append(f"### {name}さんのインタビュー\n\n{formatted}")
    combined_chat_text = "\n\n---\n\n".join(all_chat_sections)

    # Pass 1: 全インタビューから引用・要点抽出（人物属性付き）
    pass1_messages = [
        {"role": "system", "content": get_merged_article_pass1_prompt(people, plan)},
        {
            "role": "user",
            "content": f"以下の複数インタビュー記録から記事素材を抽出してください。\n\n{combined_chat_text}",
        },
    ]
    pass1_result = await chat_completion(
        pass1_messages, temperature=0.3, max_completion_tokens=4096
    )

    # Pass 2: マージ記事構成
    pass2_system = get_merged_article_pass2_prompt(pass1_result, plan)
    pass2_messages = [
        {"role": "system", "content": pass2_system},
        {
            "role": "user",
            "content": (
                f"以下の素材と記録をもとに、複数名のWantedly風直接話法Q&Aインタビュー記事をMarkdown形式で作成してください。\n\n"
                f"## 参考スタイル例\n{style_example}\n\n"
                f"## インタビュー記録\n{combined_chat_text}"
            ),
        },
    ]
    result = await chat_completion(
        pass2_messages, temperature=0.5, max_completion_tokens=8192
    )
    return _strip_code_fence(result)
