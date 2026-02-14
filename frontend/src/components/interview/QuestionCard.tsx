"use client";

interface Props {
  question: string;
  isStreaming: boolean;
}

export default function QuestionCard({ question, isStreaming }: Props) {
  if (!question) return null;

  return (
    <div className="px-4">
      <div className="bg-white dark:bg-gray-900 rounded-2xl shadow-sm border border-gray-100 dark:border-gray-800 p-5">
        <div className="flex items-center gap-2 mb-3">
          <div className="w-7 h-7 rounded-full bg-blue-100 dark:bg-blue-900/50 flex items-center justify-center text-blue-600 dark:text-blue-400 text-sm">
            Q
          </div>
          <span className="text-xs text-gray-400 dark:text-gray-500 font-medium">
            インタビュアー
          </span>
        </div>
        <p className="text-base leading-relaxed text-gray-800 dark:text-gray-200 whitespace-pre-wrap">
          {question}
          {isStreaming && (
            <span className="inline-block w-1.5 h-4 ml-1 bg-blue-400 animate-pulse rounded-sm" />
          )}
        </p>
      </div>
    </div>
  );
}
