"use client";

import { useState, useEffect } from "react";
import { useRouter, useParams } from "next/navigation";
import { fetchAPI } from "@/lib/api";
import ArticlePreview from "@/components/ArticlePreview";
import ThemeToggle from "@/components/ThemeToggle";

interface GenerationResult {
  session_id: string;
  transcript: string | null;
  article: string | null;
}

export default function ResultPage() {
  const router = useRouter();
  const params = useParams();
  const sessionId = params.id as string;
  const [result, setResult] = useState<GenerationResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<"article" | "transcript">(
    "article"
  );

  useEffect(() => {
    fetchAPI<GenerationResult>(`/generation/${sessionId}`)
      .then(setResult)
      .catch(() => setResult(null))
      .finally(() => setLoading(false));
  }, [sessionId]);

  const copyToClipboard = (text: string) => {
    navigator.clipboard.writeText(text);
  };

  if (loading) {
    return (
      <main className="max-w-4xl mx-auto px-4 py-12 text-center">
        <p className="text-gray-400 dark:text-gray-500">読み込み中...</p>
      </main>
    );
  }

  if (!result) {
    return (
      <main className="max-w-4xl mx-auto px-4 py-12 text-center">
        <p className="text-gray-500 dark:text-gray-400">結果が見つかりません</p>
      </main>
    );
  }

  return (
    <main className="max-w-4xl mx-auto px-4 py-8">
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold">生成結果</h1>
        <div className="flex gap-3 items-center">
          <ThemeToggle />
          <button
            onClick={() => router.push(`/interview/${sessionId}`)}
            className="rounded-lg border border-gray-300 dark:border-gray-600 px-4 py-2 text-sm hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors"
          >
            インタビューに戻る
          </button>
          <button
            onClick={() => router.push("/")}
            className="rounded-lg border border-gray-300 dark:border-gray-600 px-4 py-2 text-sm hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors"
          >
            トップに戻る
          </button>
        </div>
      </div>

      <div className="flex gap-2 mb-6">
        <button
          onClick={() => setActiveTab("article")}
          className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
            activeTab === "article"
              ? "bg-blue-600 text-white"
              : "bg-white dark:bg-gray-800 text-gray-600 dark:text-gray-300 border border-gray-300 dark:border-gray-600 hover:bg-gray-50 dark:hover:bg-gray-700"
          }`}
        >
          記事
        </button>
        <button
          onClick={() => setActiveTab("transcript")}
          className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
            activeTab === "transcript"
              ? "bg-blue-600 text-white"
              : "bg-white dark:bg-gray-800 text-gray-600 dark:text-gray-300 border border-gray-300 dark:border-gray-600 hover:bg-gray-50 dark:hover:bg-gray-700"
          }`}
        >
          議事録
        </button>
      </div>

      {activeTab === "article" && result.article && (
        <div>
          <div className="flex justify-end mb-3">
            <button
              onClick={() => copyToClipboard(result.article!)}
              className="text-sm text-blue-600 dark:text-blue-400 hover:text-blue-800 dark:hover:text-blue-300"
            >
              Markdownをコピー
            </button>
          </div>
          <ArticlePreview content={result.article} title="インタビュー記事" />
        </div>
      )}

      {activeTab === "transcript" && result.transcript && (
        <div>
          <div className="flex justify-end mb-3">
            <button
              onClick={() => copyToClipboard(result.transcript!)}
              className="text-sm text-blue-600 dark:text-blue-400 hover:text-blue-800 dark:hover:text-blue-300"
            >
              Markdownをコピー
            </button>
          </div>
          <ArticlePreview content={result.transcript} title="議事録" />
        </div>
      )}

      {!result.article && !result.transcript && (
        <p className="text-center text-gray-400 dark:text-gray-500 py-12">
          まだ生成されていません
        </p>
      )}
    </main>
  );
}
