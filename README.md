# InterviewAI

> KINTOテクノロジーズの採用PR記事を自動生成するインタビューAIシステム

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-16-000000?logo=next.js&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![Azure OpenAI](https://img.shields.io/badge/Azure_OpenAI-gpt--5.2-0078D4?logo=microsoft-azure&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-4-06B6D4?logo=tailwindcss&logoColor=white)

## 概要

InterviewAI は、3フェーズのワークフローでインタビュー記事を作成するAIシステムです。

1. **企画** — A2UI による対話型ウィザードでインタビュー構成を設計
2. **インタビュー** — AIインタビュアーとのリアルタイムチャット（マインドマップ付き）
3. **記事生成** — トランスクリプトから Wantedly 風の採用PR記事を自動生成

複数人インタビューにも対応し、個別に実施した対話を統合した一本の記事を生成できます。

<!-- スクリーンショットをここに追加 -->

## 技術スタック

| レイヤー | 技術 |
|----------|------|
| Backend | FastAPI, Azure OpenAI (gpt-5.2), SSE (sse-starlette), Pydantic |
| Frontend | Next.js 16 (App Router), React 19, TypeScript 5, Tailwind CSS 4 |
| UI/UX | A2UI SDK v0.4.0 (protocol v0.8), react-markdown, next-themes |
| Data | JSON ファイルストレージ（DB不使用） |

## アーキテクチャ

```mermaid
flowchart LR
    subgraph Phase1["Phase 1: 企画"]
        P1[A2UI 5ステップ<br/>状態機械]
    end
    subgraph Phase2["Phase 2: インタビュー"]
        P2[SSE ストリーミング<br/>チャット]
        MM[リアルタイム<br/>マインドマップ]
        P2 --> MM
    end
    subgraph Phase3["Phase 3: 記事生成"]
        G1[Pass 1: 引用抽出]
        G2[Pass 2: Markdown記事]
        G1 --> G2
    end
    P1 -->|plan.json| P2
    P2 -->|transcript| Phase3
```

### 企画フェーズ（A2UI 5ステップ）

| Step | 内容 | LLM使用 |
|------|------|---------|
| 1 | インタビュー目的の選択 | No |
| 2 | 記事の方向性（イメージ・訴求点・対象読者） | No |
| 3 | インタビュイー情報の入力 | No |
| 4 | テーマ設計 | **Yes** |
| 5 | トーン選択（カジュアル/フォーマル/テクニカル） | No |

## セットアップ

### 前提条件

- Python 3.11+
- Node.js 20+
- Azure OpenAI リソース（デプロイ済みモデル）

### 環境変数

プロジェクトルートに `.env` を作成:

```env
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_OPENAI_API_KEY=your-api-key
AZURE_OPENAI_DEPLOYMENT=gpt-5.2
AZURE_OPENAI_API_VERSION=2025-01-01-preview
```

フロントエンドのバックエンドURL上書き（任意）:

```env
NEXT_PUBLIC_API_BASE=http://127.0.0.1:8000/api
```

### バックエンド起動

```bash
pip install -r backend/requirements.txt
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

### フロントエンド起動

```bash
cd frontend
npm install
npm run dev
```

バックエンド (http://localhost:8000) とフロントエンド (http://localhost:3000) を別ターミナルで起動してください。

## API エンドポイント

### グローバル

| Method | Path | 説明 |
|--------|------|------|
| GET | `/api/health` | ヘルスチェック |
| GET | `/api/sessions` | セッション一覧 |

### Phase 1: 企画 (`/api/planning`)

| Method | Path | 説明 |
|--------|------|------|
| POST | `/planning/start` | 新規企画セッション作成 |
| POST | `/planning/chat` | 企画チャット（SSE） |
| POST | `/planning/surface` | 現在のA2UIサーフェス取得（SSE） |
| POST | `/planning/action` | ユーザーアクション処理・ステップ遷移（SSE） |
| POST | `/planning/finalize` | 企画確定 → インタビューフェーズへ |
| GET | `/planning/{session_id}` | セッション情報取得 |

### Phase 2: インタビュー (`/api/interview`)

| Method | Path | 説明 |
|--------|------|------|
| POST | `/interview/start` | インタビュー開始（AI初回メッセージ生成） |
| POST | `/interview/chat` | インタビューチャット（SSE + マインドマップ） |
| POST | `/interview/end` | インタビュー終了 |
| GET | `/interview/{session_id}/hub` | 複数人インタビューハブ状態 |
| GET | `/interview/{session_id}/progress` | マインドマップ進捗（リロード復帰用） |
| GET | `/interview/{session_id}` | セッションデータ取得 |

### Phase 3: 記事生成 (`/api/generation`)

| Method | Path | 説明 |
|--------|------|------|
| POST | `/generation/generate` | トランスクリプト＋記事生成（SSE進捗） |
| PUT | `/generation/{session_id}` | 指示付き記事再生成 |
| GET | `/generation/{session_id}` | 生成結果取得 |

## プロジェクト構造

```
InterviewAI/
├── backend/
│   ├── main.py                  # FastAPI エントリーポイント
│   ├── config.py                # Pydantic Settings (.env読み込み)
│   ├── routers/
│   │   ├── planning.py          # Phase 1 エンドポイント
│   │   ├── interview.py         # Phase 2 エンドポイント
│   │   └── generation.py        # Phase 3 エンドポイント
│   ├── services/
│   │   ├── llm_client.py        # Azure OpenAI クライアント
│   │   ├── interview_manager.py # セッション CRUD
│   │   ├── planning_state_machine.py  # A2UI 5ステップ状態機械
│   │   ├── article_generator.py # 2パス記事生成
│   │   └── a2ui_builder.py      # A2UI v0.8 メッセージビルダー
│   ├── prompts/                 # フェーズ別システムプロンプト
│   └── references/              # 参考データ・スタイルテンプレート
├── frontend/
│   └── src/
│       ├── app/
│       │   ├── page.tsx             # ホーム（セッション一覧）
│       │   ├── planning/page.tsx    # Phase 1: 企画ウィザード
│       │   ├── interview/[id]/page.tsx  # Phase 2: インタビュー
│       │   └── result/[id]/page.tsx # Phase 3: 記事表示
│       ├── components/
│       │   ├── PlanningWizard.tsx    # A2UI 企画コンポーネント
│       │   ├── ArticlePreview.tsx    # Markdown 記事プレビュー
│       │   └── interview/           # マインドマップ・チャット等
│       ├── lib/
│       │   ├── api.ts               # API クライアント
│       │   ├── a2ui-stream.ts       # Phase 1 SSEパーサー
│       │   ├── interview-stream.ts  # Phase 2 SSEパーサー
│       │   ├── generation-stream.ts # Phase 3 SSEパーサー
│       │   └── types/               # TypeScript 型定義
│       └── hooks/                   # カスタムフック
├── data/sessions/               # セッションデータ (JSON)
├── video/                       # 参考インタビュー書き起こし
└── .env                         # 環境変数（要作成）
```

## 主要な設計方針

### SSE ストリーミング

すべてのLLMインタラクションは Server-Sent Events で配信されます。フロントエンドはネイティブ `fetch` + `ReadableStream` で受信し、外部SSEライブラリは使用していません。

イベントタイプはフェーズにより異なります:

| フェーズ | イベント |
|----------|----------|
| 企画 | `a2ui`, `done` |
| インタビュー | `message`, `done`, `mindmap` |
| 記事生成 | `progress`, `done` |

### 複数人インタビュー

セッションは人物ごとのデータを `session.interviews["0"]`, `session.interviews["1"]` 等に格納します。各人のインタビューを個別に実施し、全員完了後に統合記事を生成します。

### 記事スタイル

Wantedly の採用記事に準拠したフォーマットで出力します:

- `##` 見出し
- `――` 質問
- `「」` 引用
- `>` ブロック引用

## ライセンス

Private - All rights reserved.
