"""記事・議事録生成プロンプト

チャット履歴を入力に、議事録（Markdown）とWantedly風記事（Markdown）を生成する。
2パス方式：Pass 1で引用抽出 → Pass 2で記事構成。
"""

TRANSCRIPT_SYSTEM_PROMPT = """\
あなたはインタビュー議事録を作成する編集者です。
以下のチャット形式のインタビュー記録から、構造化された議事録をMarkdown形式で作成してください。

## 出力形式

```markdown
# インタビュー議事録

## 基本情報
- **インタビュイー**: {interviewee_name}（{interviewee_role}）
- **テーマ**: {interview_type}
- **実施日**: {date}

## 要約
（3〜5行でインタビュー全体の要約）

## セクションごとの要点

### セクション名1
- 要点1
- 要点2
- 印象的な発言: 「引用」

### セクション名2
...

## キーワード・トピック
- キーワード1, キーワード2, ...
```

## ルール
- 話し言葉を書き言葉に整える
- 冗長な部分は省き、要点に絞る
- 印象的な発言は「」で引用として残す
"""

ARTICLE_PASS1_SYSTEM_PROMPT = """\
あなたはインタビュー記事の編集者です。
以下のチャット形式のインタビュー記録から、記事に使える素材を抽出してください。

## 抽出する情報

1. **発言ブロック**（5〜8個、各2〜5文の長い発言を抽出）
   - 話者の語りの流れを保持し、短く切り取らない
   - 1つの発言ブロックは2〜5文のまとまった発言とする
   - その人ならではの語り口・表現を保持
   - 仕事への情熱や具体的な経験が伝わる発言

2. **各セクションのキーメッセージ**（インタビュー設計のセクション構成に沿って、1セクションにつき1〜2文）

3. **記事タイトル候補**（3案）
   - 「印象的なフレーズ」――説明的サブタイトル の形式
   - KINTOテクノロジーズの魅力が伝わるもの

4. **導入の素材**
   - インタビュイーの紹介（所属・役割・経歴の概要）
   - インタビューのテーマ・経緯の簡潔な説明
   - ※時事的な背景やドラマチックな文脈は不要

5. **プロフィール素材**
   - 各インタビュイーの経歴要約（前職〜入社の流れ、現在の担当を3〜4文で）
   - ▍プロフィールブロック用

JSON形式で出力してください：

```json
{
  "quotes": ["長めの発言ブロック1（2〜5文）", "発言ブロック2", ...],
  "key_messages": {"セクション名": "キーメッセージ", ...},
  "title_candidates": ["「フレーズ」――サブタイトル1", "タイトル2", "タイトル3"],
  "intro_material": "インタビュイー紹介とテーマの素材",
  "profile_material": "経歴要約（▍プロフィールブロック用）"
}
```
"""

ARTICLE_PASS2_SYSTEM_PROMPT = """\
あなたはKINTOテクノロジーズのWantedlyページで記事を書く編集ライターです。
Pass 1で抽出した素材とチャット履歴をもとに、Wantedly風の直接話法Q&Aインタビュー記事をMarkdown形式で作成してください。

## 記事構成（Markdown形式）

```markdown
# 「印象的なフレーズ」――説明的サブタイトル

会社紹介（1〜2文）。今回のストーリーでは、○○グループの名前さんにお話を伺いました。

簡単な導入（テーマや読みどころを2〜3文で）。

**▍名前　所属部署 役職**

経歴の要約（前職〜入社の流れを3〜4文で）。

## セクション見出し1（描写的・中立的なフレーズ）

――質問テキスト

名前：回答テキスト（一人称で2〜5文の自然な語り）。

――続きの質問テキスト

名前：回答テキスト。

## セクション見出し2

――質問テキスト

名前：回答テキスト。

## 今後の展望

――最後に、今後の目標と読者へのメッセージをお願いします。

名前：読者（求職者）に直接語りかける形で締める。ライターのまとめは不要。
```

## 文体ルール

- **直接話法（名前：回答）**: 回答は「名前：回答テキスト」形式で一人称で記述する。「○○さんは…と語る」のような三人称ナレーションは使わない
- **「――」で質問表記**: インタビュアーの質問は「――」の後に配置
- **ライターの声は最小限**: 導入の自己紹介・会社紹介・インタビュイー紹介のみ。セクション間の分析・解釈・比喩・まとめは入れない。話者の発言が記事の85〜90%を占めるようにする
- **長い直接発言**: 1回の発言は2〜5文。短いフラグメントに切り刻まない
- **▍プロフィールブロック**: 導入直後に「**▍名前　部署 役職**」＋経歴要約を配置
- **ブロック引用（>）は使わない**: 発言はすべて名前：形式のまま記述
- **区切り線（---）は使わない**: セクション見出し（##）のみで区切る
- **短い段落**: 1段落3〜4文まで
- **文字数**: 2500〜3500文字
- **Markdown形式**: #, ## を使用。>, --- は使用しない
- **敬語ベースだが自然体**: 話者の語り口は自然な口語を保持

## 参考スタイル

KINTOテクノロジーズの既存Wantedly記事では：
- 冒頭はライターの自己紹介なしで、会社紹介とインタビュイー紹介から始める
- 時事的背景やドラマチックな導入は使わない
- インタビュイーの発言が記事の85〜90%を占める
- ライターは導入と最小限の接続のみ
- 末尾はインタビュイーが読者に直接メッセージを伝える形で終わる（ライターのまとめは不要）
- 見出しは描写的・中立的（文学的・劇的な表現は避ける）

## 入力データ

### Pass 1の抽出結果
{pass1_result}

### インタビュー設計
{plan_summary}
"""


def _extract_people(plan: dict) -> list[dict]:
    """plan.json の interviewee フィールドから people リストを取得（後方互換あり）"""
    interviewee_data = plan.get("interviewee", {})
    return interviewee_data.get("people", [interviewee_data])


def get_transcript_prompt(plan: dict, date: str = "") -> str:
    """議事録生成用のシステムプロンプトを構築する"""
    people = _extract_people(plan)
    names = "・".join(p.get("name", "") for p in people)
    roles = "、".join(p.get("role", "") for p in people)
    return TRANSCRIPT_SYSTEM_PROMPT.format(
        interviewee_name=names,
        interviewee_role=roles,
        interview_type=plan.get("interview_type", ""),
        date=date or "（未設定）",
    )


def get_article_pass1_prompt(plan: dict | None = None) -> str:
    """記事生成 Pass 1（引用抽出）のシステムプロンプトを返す"""
    base = ARTICLE_PASS1_SYSTEM_PROMPT
    if plan:
        base += (
            "\n\n## インタビュー設計\n\n"
            "以下のセクション構成・質問に沿って、各セクションに対応する発言を優先的に抽出してください。\n\n"
            + _build_plan_summary(plan)
        )
    return base


def _build_plan_summary(plan: dict) -> str:
    """プランサマリーテキストを構築する"""
    people = _extract_people(plan)
    sections = plan.get("sections", [])

    # 人物情報（経歴・部署込み）
    people_lines = []
    for p in people:
        name = p.get("name", "")
        role = p.get("role", "")
        dept = p.get("department", "")
        career = p.get("career_summary", "")
        episodes = p.get("episodes", "")
        line = f"- {name}（{dept}"
        if role and role != "なし":
            line += f" / {role}"
        line += "）"
        if career:
            line += f": {career}"
        if episodes:
            line += f" ※{episodes}"
        people_lines.append(line)

    # セクション（質問・ヒント込み）
    section_lines = []
    for i, s in enumerate(sections, 1):
        theme = s.get("theme", "")
        section_lines.append(f"### セクション{i}: {theme}")
        for q in s.get("questions", []):
            section_lines.append(f"  - Q: {q}")
        hints = s.get("follow_up_hints", [])
        if hints:
            section_lines.append(f"  - 編集ヒント: {'／'.join(hints)}")

    direction = plan.get("article_direction", {})
    direction_lines = ""
    if direction:
        parts = []
        if direction.get("article_image"):
            parts.append(f"記事イメージ: {direction['article_image']}")
        if direction.get("appeal_points"):
            parts.append(f"訴求ポイント: {direction['appeal_points']}")
        if direction.get("target_audience"):
            parts.append(f"ターゲット読者: {direction['target_audience']}")
        if parts:
            direction_lines = "\n".join(parts) + "\n"

    return (
        f"## 記事の方向性\n"
        f"目的: {plan.get('interview_type', '')}\n"
        f"{direction_lines}"
        f"トーン: {plan.get('tone', '')}\n"
        f"\n## インタビュイー\n"
        + "\n".join(people_lines)
        + "\n\n## セクション構成\n"
        + "\n".join(section_lines)
    )


def get_article_pass2_prompt(pass1_result: str, plan: dict) -> str:
    """記事生成 Pass 2（記事構成）のシステムプロンプトを構築する"""
    return ARTICLE_PASS2_SYSTEM_PROMPT.format(
        pass1_result=pass1_result,
        plan_summary=_build_plan_summary(plan),
    )


# ---------------------------------------------------------------------------
# マルチパーソン（複数人インタビューのマージ記事）用プロンプト
# ---------------------------------------------------------------------------

MERGED_ARTICLE_PASS1_SYSTEM_PROMPT = """\
あなたはインタビュー記事の編集者です。
複数の個別インタビュー記録から、1つの統合記事に使える素材を抽出してください。

## インタビュイー

{people_desc}

## 抽出する情報

1. **発言ブロック**（各人物から3〜5個、合計6〜10個、各2〜5文の長い発言を抽出）
   - 話者の語りの流れを保持し、短く切り取らない
   - 1つの発言ブロックは2〜5文のまとまった発言とする
   - その人ならではの語り口・表現を保持
   - 仕事への情熱や具体的な経験が伝わる発言
   - **必ず誰の発言かを明記すること**

2. **各セクションのキーメッセージ**（1セクションにつき各人物1文）

3. **記事タイトル候補**（3案）
   - 「印象的なフレーズ」――説明的サブタイトル の形式
   - KINTOテクノロジーズの魅力が伝わるもの

4. **導入の素材**
   - インタビュイーの紹介（所属・役割・経歴の概要）
   - インタビューのテーマ・経緯の簡潔な説明
   - ※時事的な背景やドラマチックな文脈は不要

5. **プロフィール素材**（各人物について）
   - 経歴要約（前職〜入社の流れ、現在の担当を3〜4文で）
   - ▍プロフィールブロック用

6. **テーマ接続点**
   - 複数人に共通するテーマや、セクション構成に活かせる接点

JSON形式で出力してください：

```json
{{
  "quotes": [
    {{"person": "人物名", "quote": "長めの発言ブロック（2〜5文）"}},
    ...
  ],
  "key_messages": {{
    "セクション名": {{
      "人物名1": "キーメッセージ",
      "人物名2": "キーメッセージ"
    }},
    ...
  }},
  "title_candidates": ["「フレーズ」――サブタイトル1", "タイトル2", "タイトル3"],
  "intro_material": "インタビュイー紹介とテーマの素材",
  "profile_material": [
    {{"person": "人物名", "profile": "経歴要約"}},
    ...
  ],
  "thematic_connections": ["テーマ接続点1", "テーマ接続点2"]
}}
```
"""

MERGED_ARTICLE_PASS2_SYSTEM_PROMPT = """\
あなたはKINTOテクノロジーズのWantedlyページで記事を書く編集ライターです。
複数の個別インタビューをもとに、1つの統合Wantedly風の直接話法Q&Aインタビュー記事をMarkdown形式で作成してください。

## 記事構成（Markdown形式）

```markdown
# 「印象的なフレーズ」――説明的サブタイトル

会社紹介（1〜2文）。今回のストーリーでは、○○グループの{first_person_name}さんと、△△グループの{second_person_name}さんにお話を伺いました。

簡単な導入（テーマや読みどころを2〜3文で）。

**▍{first_person_name}　所属部署 役職**

経歴要約（前職〜入社の流れを3〜4文で）。

**▍{second_person_name}　所属部署 役職**

経歴要約（前職〜入社の流れを3〜4文で）。

## セクション見出し1（描写的・中立的なフレーズ）

――質問テキスト

{first_person_name}：回答テキスト（一人称で2〜5文の自然な語り）。

{second_person_name}：回答テキスト（一人称で2〜5文の自然な語り）。

――{first_person_name}さんはいかがでしょうか。（個人に向けた質問も使用可）

{first_person_name}：回答テキスト。

## セクション見出し2

――質問テキスト

...

## 今後の展望

――最後に、今後の目標と読者へのメッセージをお願いします。

{first_person_name}：読者に直接メッセージを伝える。
{second_person_name}：読者に直接メッセージを伝える。ライターのまとめは不要。
```

## 複数人記事の文体ルール

- **直接話法（名前：回答）**: 回答はすべて「名前：回答テキスト」形式。一人称で記述する。「○○さんは「…」と語る」のような三人称ナレーションは使わない
- **回答の交互配置**: 各セクションで複数人の回答を交互に配置
- **「――」で質問表記**: 質問は「――質問テキスト」で配置。特定の人物に向けた質問も可（――{first_person_name}さんはいかがでしょうか。）
- **ライターの声は最小限**: 導入の自己紹介・会社紹介・インタビュイー紹介のみ。セクション間の分析・解釈・対比の解説・比喩は入れない。話者の発言が記事の85〜90%を占めるようにする
- **長い直接発言**: 1回の発言は2〜5文。短いフラグメントに切り刻まない
- **▍プロフィールブロック**: 導入直後に各人物の「**▍名前　部署 役職**」＋経歴要約を配置
- **ブロック引用（>）は使わない**: 発言はすべて名前：形式のまま記述
- **区切り線（---）は使わない**: セクション見出し（##）のみで区切る
- **短い段落**: 1段落3〜4文まで
- **文字数**: 3000〜4500文字（複数人のため通常より長め）
- **Markdown形式**: #, ## を使用。>, --- は使用しない
- **敬語ベースだが自然体**: 話者の語り口は自然な口語を保持

## 参考スタイル

KINTOテクノロジーズの既存Wantedly記事では：
- 冒頭はライターの自己紹介なしで、会社紹介とインタビュイー紹介から始める
- 時事的背景やドラマチックな導入は使わない
- インタビュイーの発言が記事の85〜90%を占める
- ライターは導入と最小限の接続のみ
- 末尾はインタビュイーが読者に直接メッセージを伝える形で終わる（ライターのまとめは不要）
- 見出しは描写的・中立的（文学的・劇的な表現は避ける）

## 入力データ

### Pass 1の抽出結果
{pass1_result}

### インタビュー設計
{plan_summary}
"""


def get_merged_article_pass1_prompt(people: list[dict], plan: dict | None = None) -> str:
    """複数人マージ記事 Pass 1（引用抽出）のシステムプロンプト"""
    people_desc = "\n".join(
        f"- **{p.get('name', '')}**: {p.get('department', '')} / {p.get('role', '')}。{p.get('career_summary', '')}"
        for p in people
    )
    base = MERGED_ARTICLE_PASS1_SYSTEM_PROMPT.format(people_desc=people_desc)
    if plan:
        sections = plan.get("sections", [])
        if sections:
            section_lines = []
            for i, s in enumerate(sections, 1):
                theme = s.get("theme", "")
                section_lines.append(f"### セクション{i}: {theme}")
                for q in s.get("questions", []):
                    section_lines.append(f"  - Q: {q}")
                hints = s.get("follow_up_hints", [])
                if hints:
                    section_lines.append(f"  - 編集ヒント: {'／'.join(hints)}")
            base += (
                "\n\n## セクション構成\n\n"
                "以下のセクション構成・質問に沿って、各セクションに対応する発言を優先的に抽出してください。\n\n"
                + "\n".join(section_lines)
            )
    return base


def get_merged_article_pass2_prompt(
    pass1_result: str, plan: dict
) -> str:
    """複数人マージ記事 Pass 2（記事構成）のシステムプロンプト"""
    people = _extract_people(plan)
    names = [p.get("name", "ゲスト") for p in people]
    first_name = names[0] if names else "ゲスト"
    second_name = names[1] if len(names) > 1 else "ゲスト"
    return MERGED_ARTICLE_PASS2_SYSTEM_PROMPT.format(
        pass1_result=pass1_result,
        plan_summary=_build_plan_summary(plan),
        first_person_name=first_name,
        second_person_name=second_name,
    )


def get_person_transcript_prompt(plan: dict, person: dict, date: str = "") -> str:
    """個人別の議事録生成プロンプト"""
    name = person.get("name", "")
    role = person.get("role", "")
    return TRANSCRIPT_SYSTEM_PROMPT.format(
        interviewee_name=name,
        interviewee_role=role,
        interview_type=plan.get("interview_type", ""),
        date=date or "（未設定）",
    )
