"use client";

import { useState, useEffect, useCallback, useRef } from "react";
import { useRouter } from "next/navigation";
import { fetchAPI } from "@/lib/api";
import {
  streamGeneration,
  streamRegeneration,
  type GenerationProgress,
} from "@/lib/generation-stream";
import ThemeToggle from "@/components/ThemeToggle";
import type { InterviewHubData, PersonStatus } from "@/lib/types/interview";

interface Props {
  sessionId: string;
}

const statusLabel = (status: PersonStatus) => {
  switch (status) {
    case "not_started":
      return "未開始";
    case "in_progress":
      return "進行中";
    case "completed":
      return "完了";
  }
};

const statusColor = (status: PersonStatus) => {
  switch (status) {
    case "not_started":
      return "bg-gray-100 text-gray-600 dark:bg-gray-800 dark:text-gray-400";
    case "in_progress":
      return "bg-blue-100 text-blue-700 dark:bg-blue-900 dark:text-blue-300";
    case "completed":
      return "bg-green-100 text-green-700 dark:bg-green-900 dark:text-green-300";
  }
};

const actionLabel = (status: PersonStatus) => {
  switch (status) {
    case "not_started":
      return "インタビュー開始";
    case "in_progress":
      return "インタビューを続ける";
    case "completed":
      return "完了済み";
  }
};

function ProgressCard({ progress }: { progress: GenerationProgress | null }) {
  const percent =
    progress && progress.total_steps > 0
      ? Math.round(((progress.step - 1) / progress.total_steps) * 100)
      : 0;

  return (
    <div className="mt-6 max-w-md mx-auto">
      <div className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-700 p-5">
        <div className="flex items-center justify-center gap-3 mb-4">
          <span className="animate-spin rounded-full h-5 w-5 border-2 border-green-500 border-t-transparent" />
          <span className="text-sm font-medium text-gray-700 dark:text-gray-300">
            {progress?.label || "準備中..."}
          </span>
        </div>
        <div className="w-full bg-gray-200 dark:bg-gray-700 rounded-full h-2 mb-2">
          <div
            className="bg-green-500 h-2 rounded-full transition-all duration-500 ease-out"
            style={{ width: `${percent}%` }}
          />
        </div>
        {progress && (
          <p className="text-xs text-gray-400 dark:text-gray-500 text-center">
            ステップ {progress.step} / {progress.total_steps}
          </p>
        )}
      </div>
    </div>
  );
}

export default function InterviewHub({ sessionId }: Props) {
  const router = useRouter();
  const [hub, setHub] = useState<InterviewHubData | null>(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [regenerating, setRegenerating] = useState(false);
  const [progress, setProgress] = useState<GenerationProgress | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const fetchHub = useCallback(async () => {
    try {
      const data = await fetchAPI<InterviewHubData>(
        `/interview/${sessionId}/hub`,
      );
      setHub(data);
    } catch (err) {
      console.error("Hub fetch failed:", err);
    } finally {
      setLoading(false);
    }
  }, [sessionId]);

  useEffect(() => {
    fetchHub();
  }, [fetchHub]);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  const handleStartPerson = (personIndex: number) => {
    router.push(`/interview/${sessionId}?person=${personIndex}`);
  };

  const handleReviewPerson = (personIndex: number) => {
    router.push(`/interview/${sessionId}?person=${personIndex}&mode=review`);
  };

  const handleRegenerate = () => {
    setRegenerating(true);
    setProgress(null);

    abortRef.current = streamRegeneration(
      sessionId,
      (p) => setProgress(p),
      () => router.push(`/result/${sessionId}`),
      (err) => {
        setRegenerating(false);
        setProgress(null);
        alert(`再生成エラー: ${err.message}`);
      },
    );
  };

  const handleGenerate = () => {
    setGenerating(true);
    setProgress(null);

    abortRef.current = streamGeneration(
      sessionId,
      (p) => setProgress(p),
      () => router.push(`/result/${sessionId}`),
      (err) => {
        setGenerating(false);
        setProgress(null);
        alert(`エラー: ${err.message}`);
      },
    );
  };

  if (loading) {
    return (
      <main className="flex h-screen items-center justify-center bg-gray-50 dark:bg-gray-950">
        <p className="text-gray-400 dark:text-gray-500">読み込み中...</p>
      </main>
    );
  }

  if (!hub) {
    return (
      <main className="flex h-screen items-center justify-center bg-gray-50 dark:bg-gray-950">
        <p className="text-red-500">セッションの読み込みに失敗しました</p>
      </main>
    );
  }

  const completedCount = hub.people.filter(
    (p) => p.status === "completed",
  ).length;
  const hasInProgress = hub.people.some((p) => p.status === "in_progress");
  const isArticleGenerated = hub.has_article || hub.phase === "completed";

  return (
    <main className="flex flex-col h-screen bg-gray-50 dark:bg-gray-950">
      {/* ヘッダー */}
      <header className="border-b border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-900 px-6 py-4 flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold">
            {hub.phase === "completed" ? "セッション管理" : "Phase 2: インタビュー"}
          </h1>
          <p className="text-sm text-gray-400 dark:text-gray-500">
            {completedCount}/{hub.people.length} 人完了
          </p>
        </div>
        <div className="flex gap-3 items-center">
          <ThemeToggle />
          <button
            onClick={() => router.push("/")}
            className="rounded-lg border border-gray-300 dark:border-gray-600 px-4 py-2 text-sm hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors"
          >
            トップに戻る
          </button>
        </div>
      </header>

      {/* メインコンテンツ */}
      <div className="flex-1 overflow-auto">
        <div className="max-w-2xl mx-auto px-4 py-8">
          <h2 className="text-lg font-semibold text-gray-700 dark:text-gray-300 mb-6">
            インタビュイー一覧
          </h2>

          <div className="space-y-4">
            {hub.people.map((person) => {
              const isCompleted = person.status === "completed";
              const isBlocked =
                hasInProgress && person.status !== "in_progress";

              return (
                <div
                  key={person.index}
                  className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-700 p-5 flex items-center justify-between"
                >
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-3 mb-1">
                      <p className="text-lg font-semibold truncate">
                        {person.name}
                      </p>
                      <span
                        className={`text-xs font-medium px-2.5 py-0.5 rounded-full ${statusColor(person.status)}`}
                      >
                        {statusLabel(person.status)}
                      </span>
                    </div>
                    <p className="text-sm text-gray-500 dark:text-gray-400">
                      {person.department}
                      {person.role && ` / ${person.role}`}
                    </p>
                    {person.message_count > 0 && (
                      <p className="text-xs text-gray-400 dark:text-gray-500 mt-1">
                        {person.message_count} メッセージ
                      </p>
                    )}
                  </div>

                  {isCompleted ? (
                    <button
                      onClick={() => handleReviewPerson(person.index)}
                      className="rounded-lg px-5 py-2.5 text-sm font-medium transition-colors whitespace-nowrap ml-4 border border-green-300 dark:border-green-700 text-green-700 dark:text-green-300 hover:bg-green-50 dark:hover:bg-green-900/50"
                    >
                      会話を見る
                    </button>
                  ) : (
                    <button
                      onClick={() => handleStartPerson(person.index)}
                      disabled={isBlocked}
                      className={`rounded-lg px-5 py-2.5 text-sm font-medium transition-colors whitespace-nowrap ml-4 ${
                        isBlocked
                          ? "bg-gray-100 text-gray-400 dark:bg-gray-800 dark:text-gray-600 cursor-not-allowed"
                          : "bg-blue-600 text-white hover:bg-blue-700"
                      }`}
                    >
                      {actionLabel(person.status)}
                    </button>
                  )}
                </div>
              );
            })}
          </div>

          {/* 記事ステータス */}
          {hub.all_completed && isArticleGenerated && (
            <div className="mt-6 bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-700 p-5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium px-2.5 py-0.5 rounded-full bg-green-100 text-green-700 dark:bg-green-900 dark:text-green-300">
                  記事生成済み
                </span>
                <div className="flex gap-3">
                  <button
                    onClick={() => router.push(`/result/${sessionId}`)}
                    className="rounded-lg px-5 py-2.5 text-sm font-medium bg-blue-600 text-white hover:bg-blue-700 transition-colors"
                  >
                    記事を見る
                  </button>
                  <button
                    onClick={handleRegenerate}
                    disabled={regenerating}
                    className="rounded-lg px-5 py-2.5 text-sm font-medium border border-gray-300 dark:border-gray-600 text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors disabled:opacity-50"
                  >
                    {regenerating ? "再生成中..." : "記事を再生成"}
                  </button>
                </div>
              </div>

              {/* 再生成時の進捗表示 */}
              {regenerating && <ProgressCard progress={progress} />}
            </div>
          )}

          {/* 記事生成ボタン & 進捗（未生成時のみ） */}
          {!isArticleGenerated && (
            <div className="mt-8 text-center">
              <button
                onClick={handleGenerate}
                disabled={!hub.all_completed || generating}
                className={`rounded-xl px-8 py-4 font-semibold text-lg transition-colors shadow-md ${
                  hub.all_completed && !generating
                    ? "bg-green-600 text-white hover:bg-green-700"
                    : "bg-gray-200 text-gray-400 dark:bg-gray-800 dark:text-gray-600 cursor-not-allowed"
                }`}
              >
                {generating
                  ? "記事を生成中..."
                  : hub.all_completed
                    ? "記事を生成する"
                    : "全員のインタビュー完了後に記事生成できます"}
              </button>

              {/* 進捗表示 */}
              {generating && <ProgressCard progress={progress} />}
            </div>
          )}
        </div>
      </div>
    </main>
  );
}
