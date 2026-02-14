"use client";

import type { MindMapEdge as EdgeData } from "@/lib/types/interview";

interface Props {
  edge: EdgeData;
}

export default function MindMapEdge({ edge }: Props) {
  return (
    <path
      d={edge.path}
      fill="none"
      stroke={
        edge.isActiveBranch
          ? "var(--mindmap-edge-active)"
          : "var(--mindmap-edge)"
      }
      strokeWidth={edge.isActiveBranch ? 2 : 1}
      strokeLinecap="round"
      style={{
        transition: "d 600ms ease, stroke 400ms ease, stroke-width 400ms ease",
      }}
    />
  );
}
