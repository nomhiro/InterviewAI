"use client";

interface Props {
  zoom: number;
  onZoomIn: () => void;
  onZoomOut: () => void;
  onReset: () => void;
}

const btnClass =
  "w-8 h-8 rounded-lg bg-white dark:bg-gray-800 border border-gray-300 dark:border-gray-600 " +
  "text-gray-700 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-gray-700 " +
  "flex items-center justify-center shadow-sm transition-colors select-none";

export default function MindMapZoomControls({
  zoom,
  onZoomIn,
  onZoomOut,
  onReset,
}: Props) {
  return (
    <div className="absolute bottom-3 right-3 flex flex-col gap-1 z-40">
      <button onClick={onZoomIn} className={btnClass} title="ズームイン">
        <span className="text-lg font-bold leading-none">+</span>
      </button>
      <button
        onClick={onReset}
        className={btnClass}
        title="リセット"
      >
        <span className="text-[10px] font-semibold leading-none">
          {Math.round(zoom * 100)}%
        </span>
      </button>
      <button onClick={onZoomOut} className={btnClass} title="ズームアウト">
        <span className="text-lg font-bold leading-none">&minus;</span>
      </button>
    </div>
  );
}
