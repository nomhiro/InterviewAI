"use client";

import type { MindMapNode } from "@/lib/types/interview";

interface Props {
  node: MindMapNode;
  position: { x: number; y: number };
  onClose: () => void;
}

export default function MindMapTooltip({ node, position, onClose }: Props) {
  return (
    <div
      className="absolute z-50 max-w-[280px] rounded-xl bg-white dark:bg-gray-900 shadow-lg border border-gray-200 dark:border-gray-700 p-4"
      style={{
        left: `clamp(0px, ${position.x}px, calc(100% - 290px))`,
        top: `clamp(0px, ${position.y}px, calc(100% - 80px))`,
      }}
    >
      <div className="flex items-center justify-between mb-2">
        <span className="text-sm font-semibold text-gray-800 dark:text-gray-200">
          {node.fullLabel}
        </span>
        <button
          onClick={onClose}
          className="text-gray-400 hover:text-gray-600 dark:hover:text-gray-300 text-lg leading-none ml-3"
        >
          &times;
        </button>
      </div>
      <div className="text-xs text-gray-500 dark:text-gray-400">
        {node.level === 0 && "インタビュー全体"}
        {node.level === 1 && (
          <span>
            セクション{" "}
            <span
              className={`inline-block px-1.5 py-0.5 rounded text-white text-[10px] ${
                node.status === "completed"
                  ? "bg-green-500"
                  : node.status === "active"
                    ? "bg-blue-500"
                    : "bg-gray-400"
              }`}
            >
              {node.status === "completed"
                ? "完了"
                : node.status === "active"
                  ? "進行中"
                  : "未開始"}
            </span>
            <p className="mt-1 text-[10px] text-gray-400">
              クリックでサブトピックを表示/非表示
            </p>
          </span>
        )}
        {node.level === 2 && "トピック"}
        {node.level === 3 && "サブトピック（深掘り）"}
      </div>
    </div>
  );
}
