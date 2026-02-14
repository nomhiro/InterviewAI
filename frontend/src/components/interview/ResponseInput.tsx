"use client";

import { useState } from "react";
import { useAutoResizeTextarea } from "@/hooks/useAutoResizeTextarea";

interface Props {
  onSend: (text: string) => void;
  disabled: boolean;
}

export default function ResponseInput({ onSend, disabled }: Props) {
  const [input, setInput] = useState("");
  const textareaRef = useAutoResizeTextarea(input);

  const handleSend = () => {
    if (!input.trim() || disabled) return;
    onSend(input.trim());
    setInput("");
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div className="px-4 pb-3">
      <div className="flex gap-3">
        <textarea
          ref={textareaRef}
          className="flex-1 resize-none rounded-xl border-2 border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-900 dark:text-gray-100 px-4 py-3 text-sm focus:outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 transition-all min-h-[2.75rem]"
          rows={1}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="回答を入力してください..."
          disabled={disabled}
        />
        <button
          className="self-end rounded-xl bg-blue-600 px-5 py-3 text-white text-sm font-medium hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          onClick={handleSend}
          disabled={disabled || !input.trim()}
        >
          送信
        </button>
      </div>
    </div>
  );
}
