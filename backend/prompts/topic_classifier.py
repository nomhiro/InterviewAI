"""トピック分類プロンプト

インタビュー会話履歴を分析し、探索済みトピックのツリー構造を返す。
マインドマップ可視化用のメタデータを生成する軽量分類コール。
"""

TOPIC_CLASSIFY_PROMPT = """\
あなたはインタビュー進行を分析するアシスタントです。
以下のインタビュー設計と会話履歴を見て、現在のインタビュー状態をJSON形式で返してください。

## セクション構成
{sections_json}

## 会話履歴（直近のやり取り）
{recent_messages}

## 出力形式（JSONのみ、他のテキストは不要）
{{
  "current_section": <1始まりのセクション番号>,
  "explored_topics": [
    {{
      "section": "<セクションのテーマ名（短縮）>",
      "topics": [
        {{
          "name": "<話題名（12文字以内、マップ表示用）>",
          "full_name": "<話題の説明的な名前（20文字以内、ツールチップ用）>",
          "subtopics": [
            {{
              "short": "<サブトピック短縮名（10文字以内、マップ表示用）>",
              "full": "<サブトピックの説明（18文字以内、ツールチップ用）>"
            }}
          ]
        }}
      ]
    }}
  ],
  "active_topic": "<現在話している話題名>",
  "completed_sections": [<完了済みセクション番号のリスト>],
  "progress_percent": <0-100の進捗率>
}}

## ルール
- explored_topics には会話で実際に触れたセクションのみ含める
- topics の name はマップ表示用の短い話題名（例：「転職のきっかけ」「クラウドセキュリティ」）
- topics の full_name はツールチップ表示用の説明的な名前（例：「大手SIerから転職を決意した理由」「前職での技術的裁量の限界」）
- subtopics の short は深掘りの短い表示名（例：「技術的裁量」「AI領域の選択」）
- subtopics の full は説明的な表示名（例：「前職での技術的裁量の不足」「AI領域を選んだ理由」）
- まだ触れていないセクションは explored_topics に含めない
- progress_percent は完了セクション数と現セクションの進み具合から推定
- active_topic は現在の会話で最後に話されている話題名
"""


def build_topic_classify_prompt(
    plan_sections: list[dict],
    messages: list[dict],
    max_recent: int = 10,
) -> list[dict]:
    """トピック分類用のメッセージリストを構築する"""
    import json

    sections_json = json.dumps(
        [
            {
                "index": i + 1,
                "theme": s.get("theme", ""),
                "questions": s.get("questions", []),
                "follow_up_hints": s.get("follow_up_hints", []),
            }
            for i, s in enumerate(plan_sections)
        ],
        ensure_ascii=False,
        indent=2,
    )

    recent = messages[-max_recent:] if len(messages) > max_recent else messages
    recent_text = "\n".join(
        f"[{m['role']}]: {m['content'][:200]}" for m in recent
    )

    prompt = TOPIC_CLASSIFY_PROMPT.format(
        sections_json=sections_json,
        recent_messages=recent_text,
    )

    return [
        {"role": "system", "content": prompt},
        {"role": "user", "content": "上記の会話を分析し、JSONのみを返してください。"},
    ]
