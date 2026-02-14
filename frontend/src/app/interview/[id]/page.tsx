"use client";

import { Suspense } from "react";
import { useParams, useSearchParams } from "next/navigation";
import { useState, useEffect } from "react";
import { fetchAPI } from "@/lib/api";
import InterviewLayout from "@/components/interview/InterviewLayout";
import InterviewHub from "@/components/interview/InterviewHub";

function InterviewPageContent() {
  const params = useParams();
  const searchParams = useSearchParams();
  const sessionId = params.id as string;
  const personParam = searchParams.get("person");
  const modeParam = searchParams.get("mode");

  const [peopleCount, setPeopleCount] = useState<number | null>(null);
  const [sessionPhase, setSessionPhase] = useState<string | null>(null);

  useEffect(() => {
    // person パラメータがない場合のみ人数を確認
    if (personParam !== null) return;

    fetchAPI<{
      session_id: string;
      phase: string;
      plan: { interviewee?: { people?: unknown[] } } | null;
    }>(`/interview/${sessionId}`)
      .then((data) => {
        const people = data.plan?.interviewee?.people ?? [];
        setPeopleCount(people.length);
        setSessionPhase(data.phase);
      })
      .catch(() => {
        setPeopleCount(1);
        setSessionPhase("interview");
      });
  }, [sessionId, personParam]);

  // person パラメータがある場合: 個別インタビュー画面
  if (personParam !== null) {
    return (
      <InterviewLayout
        sessionId={sessionId}
        personIndex={parseInt(personParam, 10)}
        readOnly={modeParam === "review"}
      />
    );
  }

  // 人数・フェーズを確認中
  if (peopleCount === null || sessionPhase === null) {
    return (
      <main className="flex h-screen items-center justify-center bg-gray-50 dark:bg-gray-950">
        <p className="text-gray-400 dark:text-gray-500">読み込み中...</p>
      </main>
    );
  }

  // シングルパーソン かつ インタビュー進行中: 直接インタビュー画面
  if (peopleCount <= 1 && sessionPhase === "interview") {
    return <InterviewLayout sessionId={sessionId} personIndex={0} />;
  }

  // マルチパーソン or 完了済み: Hub画面
  return <InterviewHub sessionId={sessionId} />;
}

export default function InterviewPage() {
  return (
    <Suspense
      fallback={
        <main className="flex h-screen items-center justify-center bg-gray-50 dark:bg-gray-950">
          <p className="text-gray-400 dark:text-gray-500">読み込み中...</p>
        </main>
      }
    >
      <InterviewPageContent />
    </Suspense>
  );
}
