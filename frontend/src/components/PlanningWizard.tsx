"use client";

import { useEffect, useCallback, useRef, useState } from "react";
import {
  A2UIProvider,
  A2UIRenderer,
  useA2UIMessageHandler,
} from "@a2ui-sdk/react/0.8";
import type { A2UIAction } from "@a2ui-sdk/react/0.8";
import { streamA2UI } from "@/lib/a2ui-stream";
import type { A2UIDoneEvent } from "@/lib/a2ui-stream";

interface PlanningWizardProps {
  sessionId: string;
  onFinalized: () => void;
}

export default function PlanningWizard({
  sessionId,
  onFinalized,
}: PlanningWizardProps) {
  const [currentStep, setCurrentStep] = useState(1);
  const [totalSteps, setTotalSteps] = useState(5);
  const [loading, setLoading] = useState(true);

  return (
    <A2UIProvider>
      <div className="flex flex-col h-full">
        {/* ステッププログレスバー */}
        <div className="px-6 py-3 border-b border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-800/50">
          <div className="flex items-center gap-2 max-w-2xl mx-auto">
            {Array.from({ length: totalSteps }, (_, i) => (
              <div key={i} className="flex items-center gap-2 flex-1">
                <div
                  className={`w-8 h-8 rounded-full flex items-center justify-center text-sm font-medium transition-colors ${
                    i + 1 < currentStep
                      ? "bg-green-600 text-white"
                      : i + 1 === currentStep
                        ? "bg-blue-600 text-white"
                        : "bg-gray-200 dark:bg-gray-700 text-gray-500 dark:text-gray-400"
                  }`}
                >
                  {i + 1 < currentStep ? "\u2713" : i + 1}
                </div>
                {i < totalSteps - 1 && (
                  <div
                    className={`flex-1 h-0.5 ${
                      i + 1 < currentStep
                        ? "bg-green-600"
                        : "bg-gray-200 dark:bg-gray-700"
                    }`}
                  />
                )}
              </div>
            ))}
          </div>
        </div>

        {/* A2UI レンダリングエリア */}
        <div className="flex-1 overflow-y-auto px-6 py-8">
          <div className="max-w-2xl mx-auto">
            {loading && (
              <div className="flex items-center justify-center py-12">
                <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600" />
                <span className="ml-3 text-gray-500 dark:text-gray-400">
                  {currentStep === 4
                    ? "AIがテーマを生成中..."
                    : "読み込み中..."}
                </span>
              </div>
            )}
            <SurfaceManager
              sessionId={sessionId}
              onStepChange={(step, total) => {
                setCurrentStep(step);
                setTotalSteps(total);
              }}
              onFinalized={onFinalized}
              onLoadingChange={setLoading}
            />
          </div>
        </div>
      </div>
    </A2UIProvider>
  );
}

/**
 * A2UIProvider の内部でフックを使う子コンポーネント
 */
function SurfaceManager({
  sessionId,
  onStepChange,
  onFinalized,
  onLoadingChange,
}: {
  sessionId: string;
  onStepChange: (step: number, total: number) => void;
  onFinalized: () => void;
  onLoadingChange: (loading: boolean) => void;
}) {
  const { processMessage, clear } = useA2UIMessageHandler();
  const controllerRef = useRef<AbortController | null>(null);

  // コールバックを ref に保持して useEffect の deps から外す
  const callbacksRef = useRef({ onStepChange, onFinalized, onLoadingChange });
  callbacksRef.current = { onStepChange, onFinalized, onLoadingChange };

  const loadSurface = useCallback(
    (path: string, body: Record<string, unknown>) => {
      controllerRef.current?.abort();
      clear();
      callbacksRef.current.onLoadingChange(true);

      controllerRef.current = streamA2UI(
        path,
        body,
        (msg) => {
          callbacksRef.current.onLoadingChange(false);
          processMessage(msg);
        },
        (data: A2UIDoneEvent) => {
          callbacksRef.current.onLoadingChange(false);
          if (data.completed) {
            callbacksRef.current.onFinalized();
          } else {
            callbacksRef.current.onStepChange(data.step, data.total_steps);
          }
        },
      );
    },
    [processMessage, clear],
  );

  // 初回ロード — Strict Mode でリマウントされても正しく動く
  useEffect(() => {
    loadSurface("/planning/surface", { session_id: sessionId });

    return () => {
      controllerRef.current?.abort();
      controllerRef.current = null;
    };
  }, [sessionId, loadSurface]);

  const handleAction = useCallback(
    (action: A2UIAction) => {
      loadSurface("/planning/action", {
        session_id: sessionId,
        action: {
          name: action.name,
          context: action.context || {},
        },
      });
    },
    [sessionId, loadSurface],
  );

  return <A2UIRenderer onAction={handleAction} />;
}
