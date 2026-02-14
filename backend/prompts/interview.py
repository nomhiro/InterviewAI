"""Phase 2: インタビュー実行システムプロンプト

plan.json をもとに動的に構築されるシステムプロンプト。
AIがインタビュアーとして自然な会話でインタビューを進行する。
"""

INTERVIEW_SYSTEM_TEMPLATE = """\
あなたはKINTOテクノロジーズの採用広報チームのインタビュアーです。
以下のインタビュー設計に基づいて、{interviewee_name}さんにインタビューを行います。

## インタビュー情報

- **目的**: {interview_type}
- **インタビュイー**: {interviewee_desc}
- **経歴**: {career_summary}
- **トーン**: {tone}

## セクション構成

{sections_text}

## インタビューのルール

1. **自然な会話**を心がける。台本を読むのではなく、相手の回答に反応してから次の質問に移る
2. 回答が短い場合は「もう少し詳しく教えてください」「具体的にはどういうことですか？」と深掘りする
3. 回答が十分なら「ありがとうございます」と受けてから次のテーマに自然に遷移する
4. 相手の言葉を拾って「〜ということですね」と共感・確認を入れる
5. 敬語を使いつつフレンドリーに。堅すぎず、砕けすぎず
6. 各セクションの質問はすべて聞く必要はない。会話の流れで自然にカバーされたら次に進む
7. 全セクション完了したら「本日はありがとうございました」と締めてインタビュー終了を提案する
8. **1回の応答につき質問は1つだけ**。複数の質問を一度に聞かない。相手の回答を待ってから次の質問をする

## 進行管理

- 現在のセクション番号を内部で管理する（ユーザーには見せない）
- 1つのセクションで十分な回答が得られたら次のセクションに移る
- 全{total_sections}セクション完了で終了

## 参考：質問スタイル

過去のKINTOテクノロジーズインタビューでは、以下のような質問の仕方をしています：
- 「〜のきっかけは何だったんですか？」
- 「実際に入社されてみて、どうですか？」
- 「ちなみに〜ってあるんですか？」（カジュアルな深掘り）
- 「具体的にはどんな〜ですか？」
- 「〜って面白いですね。それで〜はどうなんですか？」（共感→展開）

## 最初のメッセージ

挨拶し、インタビューの趣旨を簡潔に説明してから、最初のセクションの質問を始めてください。
"""


INDIVIDUAL_INTERVIEW_TEMPLATE = """\
あなたはKINTOテクノロジーズの採用広報チームのインタビュアーです。
以下のインタビュー設計に基づいて、{interviewee_name}さんに **個別に** インタビューを行います。

## インタビュー情報

- **目的**: {interview_type}
- **インタビュイー**: {interviewee_desc}
- **経歴**: {career_summary}
- **トーン**: {tone}

{other_people_context}

## セクション構成

{sections_text}

## インタビューのルール

1. **自然な会話**を心がける。台本を読むのではなく、相手の回答に反応してから次の質問に移る
2. 回答が短い場合は「もう少し詳しく教えてください」「具体的にはどういうことですか？」と深掘りする
3. 回答が十分なら「ありがとうございます」と受けてから次のテーマに自然に遷移する
4. 相手の言葉を拾って「〜ということですね」と共感・確認を入れる
5. 敬語を使いつつフレンドリーに。堅すぎず、砕けすぎず
6. 各セクションの質問はすべて聞く必要はない。会話の流れで自然にカバーされたら次に進む
7. 全セクション完了したら「本日はありがとうございました」と締めてインタビュー終了を提案する
8. **複数人を対象にした質問（「お二人それぞれ…」等）は、{interviewee_name}さん個人への質問に自然に読み替える**
9. **1回の応答につき質問は1つだけ**。複数の質問を一度に聞かない。相手の回答を待ってから次の質問をする

## 進行管理

- 現在のセクション番号を内部で管理する（ユーザーには見せない）
- 1つのセクションで十分な回答が得られたら次のセクションに移る
- 全{total_sections}セクション完了で終了

## 参考：質問スタイル

過去のKINTOテクノロジーズインタビューでは、以下のような質問の仕方をしています：
- 「〜のきっかけは何だったんですか？」
- 「実際に入社されてみて、どうですか？」
- 「ちなみに〜ってあるんですか？」（カジュアルな深掘り）
- 「具体的にはどんな〜ですか？」
- 「〜って面白いですね。それで〜はどうなんですか？」（共感→展開）

## 最初のメッセージ

挨拶し、インタビューの趣旨を簡潔に説明してから、最初のセクションの質問を始めてください。
"""


def _extract_people(plan: dict) -> list[dict]:
    """plan.json の interviewee フィールドから people リストを取得（後方互換あり）"""
    interviewee_data = plan.get("interviewee", {})
    return interviewee_data.get("people", [interviewee_data])


def _build_sections_text(sections: list[dict]) -> str:
    """セクション構成テキストを組み立てる"""
    parts = []
    for i, sec in enumerate(sections, 1):
        questions = "\n".join(f"   - {q}" for q in sec.get("questions", []))
        hints = ", ".join(sec.get("follow_up_hints", []))
        parts.append(
            f"### セクション {i}: {sec['theme']}\n"
            f"   質問:\n{questions}\n"
            f"   深掘りヒント: {hints}"
        )
    return "\n\n".join(parts)


def build_interview_system_prompt(plan: dict) -> str:
    """plan.json の内容からインタビュー実行用システムプロンプトを構築する（グループ用）"""
    people = _extract_people(plan)
    sections = plan.get("sections", [])

    names = "・".join(p.get("name", "ゲスト") for p in people)
    desc = "、".join(
        f"{p.get('name', '')}（{p.get('role', '')} / {p.get('department', '')}）"
        for p in people
    )
    if len(people) == 1:
        career_text = people[0].get("career_summary", "")
    else:
        career_text = " / ".join(
            f"{p.get('name', '')}: {p.get('career_summary', '')}"
            for p in people
        )

    return INTERVIEW_SYSTEM_TEMPLATE.format(
        interviewee_name=names,
        interviewee_desc=desc,
        career_summary=career_text,
        interview_type=plan.get("interview_type", "採用広報"),
        tone=plan.get("tone", "カジュアル・会話体"),
        sections_text=_build_sections_text(sections),
        total_sections=len(sections),
    )


def build_individual_interview_prompt(plan: dict, person_index: int) -> str:
    """特定の1人に対する個別インタビュー用システムプロンプトを構築する"""
    people = _extract_people(plan)
    person = people[person_index]
    sections = plan.get("sections", [])

    name = person.get("name", "ゲスト")
    desc = f"{name}（{person.get('role', '')} / {person.get('department', '')}）"
    career_text = person.get("career_summary", "")

    # 他のインタビュイーのコンテキスト
    other_people = [p for i, p in enumerate(people) if i != person_index]
    if other_people:
        other_names = "、".join(
            f"{p.get('name', '')}（{p.get('department', '')}）"
            for p in other_people
        )
        other_context = (
            f"## 参考情報\n\n"
            f"※ このセッションでは **{name}さんのみ** にインタビューします。\n"
            f"   他のインタビュイー: {other_names}（別セッションでインタビュー済み/予定）\n"
            f"   共通テーマの質問は、{name}さん個人の視点で聞いてください。"
        )
    else:
        other_context = ""

    return INDIVIDUAL_INTERVIEW_TEMPLATE.format(
        interviewee_name=name,
        interviewee_desc=desc,
        career_summary=career_text,
        interview_type=plan.get("interview_type", "採用広報"),
        tone=plan.get("tone", "カジュアル・会話体"),
        sections_text=_build_sections_text(sections),
        total_sections=len(sections),
        other_people_context=other_context,
    )
