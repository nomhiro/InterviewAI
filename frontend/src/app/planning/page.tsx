"use client";

import { Suspense } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import PlanningWizard from "@/components/PlanningWizard";
import ThemeToggle from "@/components/ThemeToggle";

function PlanningContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const sessionId = searchParams.get("session") || "";

  if (!sessionId) {
    return (
      <main className="max-w-3xl mx-auto px-4 py-12 text-center">
        <p className="text-gray-500 dark:text-gray-400">
          セッションIDが指定されていません
        </p>
      </main>
    );
  }

  return (
    <main className="flex flex-col h-screen">
      <header className="border-b border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-900 px-6 py-4 flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold">Phase 1: 企画壁打ち</h1>
          <p className="text-sm text-gray-400 dark:text-gray-500">
            ステップごとにインタビュー設計を作成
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

      <div className="flex-1 overflow-hidden">
        <PlanningWizard
          sessionId={sessionId}
          onFinalized={() => router.push(`/interview/${sessionId}`)}
        />
      </div>
    </main>
  );
}

export default function PlanningPage() {
  return (
    <Suspense
      fallback={
        <main className="max-w-3xl mx-auto px-4 py-12 text-center">
          <p className="text-gray-400 dark:text-gray-500">読み込み中...</p>
        </main>
      }
    >
      <PlanningContent />
    </Suspense>
  );
}
