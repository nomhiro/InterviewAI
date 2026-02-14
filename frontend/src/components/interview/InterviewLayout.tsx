"use client";

import { useState, useEffect, useRef } from "react";
import { useRouter } from "next/navigation";
import { fetchAPI } from "@/lib/api";
import {
  streamGeneration,
  type GenerationProgress,
} from "@/lib/generation-stream";
import { useInterviewState } from "./useInterviewState";
import ProgressBar from "./ProgressBar";
import MindMap from "./MindMap";
import ResponseInput from "./ResponseInput";
import ThemeToggle from "@/components/ThemeToggle";
import ReactMarkdown from "react-markdown";

interface Props {
  sessionId: string;
  personIndex?: number;
  /** 人物名（ヘッダー表示用、マルチパーソン時のみ） */
  personName?: string;
  /** 閲覧専用モード（完了済みインタビューの参照用） */
  readOnly?: boolean;
}

export default function InterviewLayout({
  sessionId,
  personIndex = 0,
  readOnly = false,
}: Props) {
  const router = useRouter();
  const state = useInterviewState(sessionId, personIndex);
  const [isMultiPerson, setIsMultiPerson] = useState(false);
  const chatEndRef = useRef<HTMLDivElement>(null);
  const [personName, setPersonName] = useState<string>("");
  const [genProgress, setGenProgress] = useState<GenerationProgress | null>(
    null,
  );
  const abortRef = useRef<AbortController | null>(null);

  // 既存セッションの場合は復元を試行 + マルチパーソン判定
  useEffect(() => {
    state.restoreProgress();

    fetchAPI<{
      session_id: string;
      phase: string;
      plan: {
        interviewee?: { people?: { name: string }[] };
      } | null;
    }>(`/interview/${sessionId}`)
      .then((data) => {
        const people = data.plan?.interviewee?.people ?? [];
        setIsMultiPerson(people.length > 1);
        if (people[personIndex]) {
          setPersonName(people[personIndex].name);
        }
      })
      .catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // チャット末尾への自動スクロール
  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [state.messages]);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  const handleEnd = async () => {
    state.setEnding(true);
    try {
      await fetchAPI<{ all_completed: boolean }>("/interview/end", {
        method: "POST",
        body: JSON.stringify({
          session_id: sessionId,
          person_index: personIndex,
        }),
      });

      if (isMultiPerson) {
        // マルチパーソン: Hub に戻る
        router.push(`/interview/${sessionId}`);
      } else {
        // シングルパーソン: SSEで記事生成（進捗表示付き）
        setGenProgress(null);
        abortRef.current = streamGeneration(
          sessionId,
          (p) => setGenProgress(p),
          () => router.push(`/result/${sessionId}`),
          (err) => {
            state.setEnding(false);
            setGenProgress(null);
            alert(`エラー: ${err.message}`);
          },
        );
      }
    } catch (e) {
      alert(`エラー: ${e instanceof Error ? e.message : "不明なエラー"}`);
      state.setEnding(false);
    }
  };

  const readOnlySuffix = readOnly ? "（閲覧）" : "";
  const headerTitle = isMultiPerson && personName
    ? `Phase 2: ${personName}さんのインタビュー${readOnlySuffix}`
    : `Phase 2: インタビュー${readOnlySuffix}`;

  const endButtonLabel = isMultiPerson
    ? "このインタビューを終了"
    : "インタビュー終了 → 記事生成";

  // 閲覧モードで復元中
  if (!state.started && readOnly) {
    return (
      <main className="flex h-screen items-center justify-center bg-gray-50 dark:bg-gray-950">
        <p className="text-gray-400 dark:text-gray-500">読み込み中...</p>
      </main>
    );
  }

  // インタビュー開始前
  if (!state.started) {
    return (
      <main className="flex flex-col h-screen">
        <header className="border-b border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-900 px-6 py-4 flex items-center justify-between">
          <div>
            <h1 className="text-xl font-bold">{headerTitle}</h1>
            <p className="text-sm text-gray-400 dark:text-gray-500">
              AIインタビュアーとの会話
            </p>
          </div>
          <div className="flex gap-3 items-center">
            <ThemeToggle />
            {isMultiPerson && (
              <button
                onClick={() => router.push(`/interview/${sessionId}`)}
                className="rounded-lg border border-gray-300 dark:border-gray-600 px-4 py-2 text-sm hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors"
              >
                Hub に戻る
              </button>
            )}
            <button
              onClick={() => router.push("/")}
              className="rounded-lg border border-gray-300 dark:border-gray-600 px-4 py-2 text-sm hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors"
            >
              トップに戻る
            </button>
          </div>
        </header>
        <div className="flex-1 flex items-center justify-center">
          <div className="text-center">
            <p className="text-gray-500 dark:text-gray-400 mb-6">
              準備ができたらインタビューを開始してください
            </p>
            <button
              onClick={state.startInterview}
              disabled={state.starting}
              className="rounded-xl bg-blue-600 px-8 py-4 text-white font-semibold text-lg hover:bg-blue-700 transition-colors shadow-md disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {state.starting ? (
                <span className="flex items-center gap-3">
                  <span className="animate-spin rounded-full h-5 w-5 border-2 border-white border-t-transparent" />
                  準備中...
                </span>
              ) : (
                "インタビューを開始する"
              )}
            </button>
          </div>
        </div>
      </main>
    );
  }

  // インタビュー進行中
  return (
    <main className="relative flex flex-col h-screen bg-gray-50 dark:bg-gray-950">
      {/* プログレスバー */}
      <ProgressBar percent={state.mindMapData.progress_percent} />

      {/* ヘッダー */}
      <header className="border-b border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-900 px-6 py-3 flex items-center justify-between">
        <div>
          <h1 className="text-lg font-bold">{headerTitle}</h1>
          <p className="text-xs text-gray-400 dark:text-gray-500">
            セクション {state.mindMapData.current_section}/{state.sections.length || "?"}
          </p>
        </div>
        <div className="flex gap-3 items-center">
          <ThemeToggle />
          {!readOnly && (
            <button
              onClick={handleEnd}
              disabled={state.ending}
              className="rounded-lg bg-red-500 px-4 py-2 text-sm text-white hover:bg-red-600 disabled:opacity-50 transition-colors"
            >
              {state.ending
                ? genProgress
                  ? genProgress.label
                  : "処理中..."
                : endButtonLabel}
            </button>
          )}
          {isMultiPerson && (
            <button
              onClick={() => router.push(`/interview/${sessionId}`)}
              className={readOnly
                ? "rounded-lg bg-blue-600 px-4 py-2 text-sm text-white hover:bg-blue-700 transition-colors"
                : "rounded-lg border border-gray-300 dark:border-gray-600 px-4 py-2 text-sm hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors"
              }
            >
              Hub に戻る
            </button>
          )}
          <button
            onClick={() => router.push("/")}
            className="rounded-lg border border-gray-300 dark:border-gray-600 px-4 py-2 text-sm hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors"
          >
            トップに戻る
          </button>
        </div>
      </header>

      {/* 記事生成中オーバーレイ（シングルパーソン時） */}
      {state.ending && genProgress && (
        <div className="absolute inset-0 z-50 flex items-center justify-center bg-black/40">
          <div className="bg-white dark:bg-gray-900 rounded-2xl border border-gray-200 dark:border-gray-700 p-8 max-w-sm w-full mx-4 shadow-xl">
            <div className="flex items-center justify-center gap-3 mb-5">
              <span className="animate-spin rounded-full h-6 w-6 border-2 border-green-500 border-t-transparent" />
              <span className="text-base font-medium text-gray-700 dark:text-gray-300">
                {genProgress.label}
              </span>
            </div>
            <div className="w-full bg-gray-200 dark:bg-gray-700 rounded-full h-2.5 mb-3">
              <div
                className="bg-green-500 h-2.5 rounded-full transition-all duration-500 ease-out"
                style={{
                  width: `${Math.round(((genProgress.step - 1) / genProgress.total_steps) * 100)}%`,
                }}
              />
            </div>
            <p className="text-sm text-gray-400 dark:text-gray-500 text-center">
              ステップ {genProgress.step} / {genProgress.total_steps}
            </p>
          </div>
        </div>
      )}

      {/* メインコンテンツ: 左右分割 */}
      <div className="flex-1 min-h-0 flex flex-col md:flex-row">
        {/* 左パネル: マインドマップ */}
        <div className="hidden md:block md:w-1/2 min-h-0 overflow-hidden border-r border-gray-200 dark:border-gray-700">
          <MindMap
            data={state.mindMapData}
            sections={state.sections}
            className="w-full h-full"
          />
        </div>

        {/* 右パネル: チャット */}
        <div className="flex-1 md:w-1/2 flex flex-col min-h-0 bg-white dark:bg-gray-900">
          {/* 会話履歴 */}
          <div className="flex-1 overflow-y-auto p-4 space-y-3">
            {state.messages.map((msg, i) => (
              <div
                key={i}
                className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}
              >
                {msg.role === "user" ? (
                  <div className="max-w-[85%] rounded-2xl px-4 py-3 text-sm whitespace-pre-wrap bg-blue-600 text-white">
                    {msg.content}
                  </div>
                ) : (
                  <div className="max-w-[85%] rounded-2xl px-4 py-3 text-sm bg-gray-100 dark:bg-gray-800 text-gray-800 dark:text-gray-200 border border-gray-200 dark:border-gray-700 prose prose-sm prose-gray dark:prose-invert max-w-none">
                    <ReactMarkdown>{msg.content}</ReactMarkdown>
                    {i === state.messages.length - 1 &&
                      state.isStreaming && (
                        <span className="inline-block w-1.5 h-4 ml-1 bg-blue-400 animate-pulse rounded-sm" />
                      )}
                  </div>
                )}
              </div>
            ))}
            <div ref={chatEndRef} />
          </div>

          {/* 入力エリア（下部固定） */}
          {readOnly ? (
            <div className="border-t border-gray-200 dark:border-gray-700 py-4 px-4 text-center">
              <p className="text-sm text-gray-400 dark:text-gray-500">
                このインタビューは完了済みです（閲覧モード）
              </p>
            </div>
          ) : (
            <div className="border-t border-gray-200 dark:border-gray-700 py-3">
              <ResponseInput
                onSend={state.sendMessage}
                disabled={state.isStreaming}
              />
            </div>
          )}
        </div>
      </div>
    </main>
  );
}
