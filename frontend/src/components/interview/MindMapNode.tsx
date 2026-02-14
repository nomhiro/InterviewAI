"use client";

import { useEffect, useState } from "react";
import type { MindMapNode as NodeData } from "@/lib/types/interview";

interface Props {
  node: NodeData;
  isSelected: boolean;
  isFocused: boolean;
  onClick: (node: NodeData, event: React.MouseEvent) => void;
}

const STATUS_FILL: Record<string, string> = {
  active: "var(--mindmap-active)",
  completed: "var(--mindmap-completed)",
  upcoming: "var(--mindmap-upcoming)",
  unexplored: "var(--mindmap-unexplored)",
};

export default function MindMapNode({ node, isSelected, isFocused, onClick }: Props) {
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    requestAnimationFrame(() => setMounted(true));
  }, []);

  const fill = STATUS_FILL[node.status] ?? STATUS_FILL.unexplored;
  const isLight = node.status === "active" || node.status === "completed";
  const textFill = isLight ? "#ffffff" : "var(--mindmap-node-text)";
  const scale = mounted ? "scale(1)" : "scale(0)";
  const opacity = mounted ? 1 : 0;
  const baseTransition =
    "transform 600ms cubic-bezier(0.34,1.56,0.64,1), opacity 400ms ease";

  // レベル0: 中心円
  if (node.level === 0) {
    return (
      <g
        data-mindmap-node
        style={{
          transform: `translate(${node.x}px, ${node.y}px)`,
          opacity,
          transition: baseTransition,
        }}
        className="cursor-pointer"
        onClick={(e) => onClick(node, e)}
      >
        <circle r={36} fill={fill} />
        <text
          textAnchor="middle"
          dy="0.35em"
          fill={textFill}
          fontSize={13}
          fontWeight="bold"
        >
          {node.label}
        </text>
      </g>
    );
  }

  // レベル1: セクション（角丸矩形）
  if (node.level === 1) {
    const w = 112;
    const h = 34;
    return (
      <g
        data-mindmap-node
        style={{
          transform: `translate(${node.x}px, ${node.y}px) ${scale}`,
          opacity,
          transition: baseTransition,
        }}
        className="cursor-pointer"
        onClick={(e) => onClick(node, e)}
      >
        {node.status === "active" && (
          <rect
            x={-w / 2 - 4}
            y={-h / 2 - 4}
            width={w + 8}
            height={h + 8}
            rx={12}
            fill="var(--mindmap-active-glow)"
            className="mindmap-pulse"
          />
        )}
        {isFocused && node.status !== "active" && (
          <rect
            x={-w / 2 - 3}
            y={-h / 2 - 3}
            width={w + 6}
            height={h + 6}
            rx={10}
            fill="none"
            stroke="var(--mindmap-edge-active)"
            strokeWidth={1.5}
            strokeDasharray="4 2"
          />
        )}
        <rect
          x={-w / 2}
          y={-h / 2}
          width={w}
          height={h}
          rx={8}
          fill={fill}
          stroke={isSelected ? "#fff" : "transparent"}
          strokeWidth={2}
        />
        <text
          textAnchor="middle"
          dy="0.35em"
          fill={textFill}
          fontSize={11}
          fontWeight={600}
        >
          {node.label}
        </text>
      </g>
    );
  }

  // レベル2: トピック（小さい角丸矩形）
  if (node.level === 2) {
    const w = 96;
    const h = 26;
    return (
      <g
        data-mindmap-node
        style={{
          transform: `translate(${node.x}px, ${node.y}px) ${scale}`,
          opacity,
          transition: baseTransition,
        }}
        className="cursor-pointer hover:brightness-110"
        onClick={(e) => onClick(node, e)}
      >
        {node.status === "active" && (
          <rect
            x={-w / 2 - 3}
            y={-h / 2 - 3}
            width={w + 6}
            height={h + 6}
            rx={9}
            fill="var(--mindmap-active-glow)"
            className="mindmap-pulse"
          />
        )}
        <rect
          x={-w / 2}
          y={-h / 2}
          width={w}
          height={h}
          rx={6}
          fill={fill}
          stroke={isSelected ? "#fff" : "transparent"}
          strokeWidth={1.5}
        />
        <text
          textAnchor="middle"
          dy="0.35em"
          fill={textFill}
          fontSize={10}
        >
          {node.label}
        </text>
      </g>
    );
  }

  // レベル3: サブトピック（円）
  return (
    <g
      data-mindmap-node
      style={{
        transform: `translate(${node.x}px, ${node.y}px) ${scale}`,
        opacity,
        transition: baseTransition,
      }}
      className="cursor-pointer hover:brightness-110"
      onClick={(e) => onClick(node, e)}
    >
      <circle r={20} fill={fill} />
      <text
        textAnchor="middle"
        dy="0.35em"
        fill={textFill}
        fontSize={9}
      >
        {node.label}
      </text>
    </g>
  );
}
