"use client";

import { useState, useCallback, useRef, useEffect } from "react";
import { useMindMapLayout } from "./useMindMapLayout";
import { useMindMapZoom } from "./useMindMapZoom";
import MindMapNodeComp from "./MindMapNode";
import MindMapEdgeComp from "./MindMapEdge";
import MindMapTooltip from "./MindMapTooltip";
import MindMapZoomControls from "./MindMapZoomControls";
import type {
  MindMapData,
  SectionPlan,
  MindMapNode,
} from "@/lib/types/interview";

interface Props {
  data: MindMapData;
  sections: SectionPlan[];
  className?: string;
}

export default function MindMap({ data, sections, className }: Props) {
  // フォーカス中のセクション（Level 3 サブトピック表示対象）
  const activeSectionIndex = data.current_section - 1;
  const [focusedSectionIndex, setFocusedSectionIndex] = useState<number | null>(null);

  // アクティブセクション変更時に自動追従
  const prevActiveRef = useRef(activeSectionIndex);
  useEffect(() => {
    if (prevActiveRef.current !== activeSectionIndex) {
      setFocusedSectionIndex(activeSectionIndex);
      prevActiveRef.current = activeSectionIndex;
    }
  }, [activeSectionIndex]);

  // 初回データ到着時にフォーカス初期化
  useEffect(() => {
    if (focusedSectionIndex === null && data.explored_topics.length > 0) {
      setFocusedSectionIndex(activeSectionIndex);
    }
  }, [data.explored_topics.length, activeSectionIndex, focusedSectionIndex]);

  const { nodes, edges } = useMindMapLayout(data, sections, focusedSectionIndex);
  const [selectedNode, setSelectedNode] = useState<MindMapNode | null>(null);
  const [tooltipPos, setTooltipPos] = useState({ x: 0, y: 0 });
  const svgRef = useRef<SVGSVGElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);

  const {
    viewBoxString,
    zoom,
    handlers,
    zoomIn,
    zoomOut,
    resetZoom,
    isPanning,
  } = useMindMapZoom(svgRef);

  const handleNodeClick = useCallback(
    (node: MindMapNode, event: React.MouseEvent) => {
      // Level 1（セクション）クリック: そのセクションにフォーカス切替
      if (node.level === 1) {
        setFocusedSectionIndex(node.sectionIndex);
      }

      const container = containerRef.current;
      if (!container) return;
      const rect = container.getBoundingClientRect();
      setTooltipPos({
        x: event.clientX - rect.left + 10,
        y: event.clientY - rect.top - 10,
      });
      setSelectedNode((prev) => (prev?.id === node.id ? null : node));
    },
    [],
  );

  // Close tooltip when panning starts
  const handleMouseDown = useCallback(
    (e: React.MouseEvent) => {
      setSelectedNode(null);
      handlers.onMouseDown(e);
    },
    [handlers],
  );

  return (
    <div ref={containerRef} className={`relative ${className ?? ""}`}>
      <svg
        ref={svgRef}
        viewBox={viewBoxString}
        className="w-full h-full"
        preserveAspectRatio="xMidYMid meet"
        style={{
          minHeight: "250px",
          cursor: isPanning ? "grabbing" : "grab",
        }}
        onMouseDown={handleMouseDown}
        onMouseMove={handlers.onMouseMove}
        onMouseUp={handlers.onMouseUp}
        onMouseLeave={handlers.onMouseLeave}
      >
        {/* エッジ（ノードの後ろ） */}
        <g>
          {edges.map((edge) => (
            <MindMapEdgeComp key={edge.id} edge={edge} />
          ))}
        </g>

        {/* ノード */}
        <g>
          {nodes.map((node) => (
            <MindMapNodeComp
              key={node.id}
              node={node}
              isSelected={selectedNode?.id === node.id}
              isFocused={node.level === 1 && node.sectionIndex === focusedSectionIndex}
              onClick={handleNodeClick}
            />
          ))}
        </g>
      </svg>

      {/* ズームコントロール */}
      <MindMapZoomControls
        zoom={zoom}
        onZoomIn={zoomIn}
        onZoomOut={zoomOut}
        onReset={resetZoom}
      />

      {/* ツールチップ（HTML overlay） */}
      {selectedNode && (
        <MindMapTooltip
          node={selectedNode}
          position={tooltipPos}
          onClose={() => setSelectedNode(null)}
        />
      )}
    </div>
  );
}
