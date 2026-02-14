"use client";

interface Props {
  percent: number;
}

export default function ProgressBar({ percent }: Props) {
  const clamped = Math.max(0, Math.min(100, percent));

  return (
    <div className="relative h-1 w-full bg-gray-200 dark:bg-gray-800">
      <div
        className="h-full bg-gradient-to-r from-blue-500 to-emerald-500"
        style={{
          width: `${clamped}%`,
          transition: "width 1000ms ease-out",
        }}
      />
      <span className="absolute right-3 -top-5 text-[11px] font-medium text-gray-500 dark:text-gray-400 tabular-nums">
        {Math.round(clamped)}%
      </span>
    </div>
  );
}
