"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { fetchAPI } from "@/lib/api";
import ThemeToggle from "@/components/ThemeToggle";

interface SessionSummary {
  id: string;
  title: string | null;
  phase: string;
  created_at: string;
  has_plan: boolean;
  has_article: boolean;
}

export default function HomePage() {
  const router = useRouter();
  const [sessions, setSessions] = useState<SessionSummary[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchAPI<{ sessions: SessionSummary[] }>("/sessions")
      .then((data) => setSessions(data.sessions))
      .catch(() => setSessions([]))
      .finally(() => setLoading(false));
  }, []);

  const startNew = async () => {
    const data = await fetchAPI<{ session_id: string }>("/planning/start", {
      method: "POST",
    });
    router.push(`/planning?session=${data.session_id}`);
  };

  const phaseLabel = (phase: string) => {
    switch (phase) {
      case "planning":
        return "企画中";
      case "interview":
        return "インタビュー中";
      case "completed":
        return "完了";
      default:
        return phase;
    }
  };

  const phaseColor = (phase: string) => {
    switch (phase) {
      case "planning":
        return "bg-yellow-100 text-yellow-800 dark:bg-yellow-900 dark:text-yellow-200";
      case "interview":
        return "bg-blue-100 text-blue-800 dark:bg-blue-900 dark:text-blue-200";
      case "completed":
        return "bg-green-100 text-green-800 dark:bg-green-900 dark:text-green-200";
      default:
        return "bg-gray-100 text-gray-800 dark:bg-gray-800 dark:text-gray-200";
    }
  };

  return (
    <main className="max-w-3xl mx-auto px-4 py-12">
      <div className="text-center mb-10 relative">
        <div className="absolute right-0 top-0">
          <ThemeToggle />
        </div>
        <h1 className="text-3xl font-bold mb-2">InterviewAI</h1>
        <p className="text-gray-500 dark:text-gray-400">
          KINTOテクノロジーズ 採用広報インタビューシステム
        </p>
      </div>

      <div className="mb-8 text-center">
        <button
          onClick={startNew}
          className="rounded-xl bg-blue-600 px-8 py-4 text-white font-semibold text-lg hover:bg-blue-700 transition-colors shadow-md"
        >
          新規インタビューを企画する
        </button>
      </div>

      {loading ? (
        <p className="text-center text-gray-400 dark:text-gray-500">読み込み中...</p>
      ) : sessions.length === 0 ? (
        <p className="text-center text-gray-400 dark:text-gray-500">
          まだセッションがありません
        </p>
      ) : (
        <div className="space-y-3">
          <h2 className="text-lg font-semibold text-gray-700 dark:text-gray-300 mb-4">
            セッション一覧
          </h2>
          {sessions.map((s) => (
            <div
              key={s.id}
              className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-700 p-4 flex items-center justify-between cursor-pointer hover:border-blue-300 dark:hover:border-blue-600 transition-colors"
              onClick={() => {
                if (s.phase === "planning") {
                  router.push(`/planning?session=${s.id}`);
                } else if (s.phase === "interview") {
                  router.push(`/interview/${s.id}`);
                } else {
                  router.push(`/interview/${s.id}`);
                }
              }}
            >
              <div className="min-w-0 flex-1">
                <p className="text-sm font-medium text-gray-900 dark:text-gray-100 truncate">
                  {s.title || s.id}
                </p>
                <p className="text-xs text-gray-400 dark:text-gray-500">
                  {s.title && <span className="font-mono mr-2">{s.id}</span>}
                  {new Date(s.created_at).toLocaleString("ja-JP")}
                </p>
              </div>
              <span
                className={`text-xs font-medium px-3 py-1 rounded-full ${phaseColor(s.phase)}`}
              >
                {phaseLabel(s.phase)}
              </span>
            </div>
          ))}
        </div>
      )}
    </main>
  );
}
