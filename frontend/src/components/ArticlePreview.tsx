"use client";

import ReactMarkdown from "react-markdown";

interface ArticlePreviewProps {
  content: string;
  title?: string;
}

export default function ArticlePreview({
  content,
  title = "生成記事",
}: ArticlePreviewProps) {
  return (
    <div className="bg-white dark:bg-gray-900 rounded-2xl shadow-sm border border-gray-200 dark:border-gray-700 overflow-hidden">
      <div className="border-b border-gray-200 dark:border-gray-700 px-6 py-4">
        <h2 className="text-lg font-semibold text-gray-800 dark:text-gray-200">{title}</h2>
      </div>
      <div className="px-6 py-6 prose prose-gray max-w-none">
        <ReactMarkdown>{content}</ReactMarkdown>
      </div>
    </div>
  );
}
