"use client";

import { useMemo } from "react";
import type {
  MindMapData,
  MindMapNode,
  MindMapEdge,
  SectionPlan,
  NodeStatus,
  SubtopicInfo,
} from "@/lib/types/interview";

/** SVG viewBox の中心座標 */
const CX = 400;
const CY = 300;

/** 各レベルの半径 */
const R1 = 160;
const R2 = 280;
const R3 = 370;

/** ラベルを指定文字数で切り詰める */
function truncate(text: string, max: number): string {
  return text.length > max ? text.slice(0, max) + "…" : text;
}

/** サブトピックの表示名・フル名を取得（string / SubtopicInfo 両対応） */
function subtopicLabels(sub: string | SubtopicInfo): { short: string; full: string } {
  if (typeof sub === "string") return { short: sub, full: sub };
  return { short: sub.short, full: sub.full };
}

/** 二次ベジェのエッジパスを計算 */
function edgePath(
  px: number,
  py: number,
  cx2: number,
  cy2: number,
): string {
  const mx = (px + cx2) / 2;
  const my = (py + cy2) / 2;
  const qx = mx + (CX - mx) * 0.25;
  const qy = my + (CY - my) * 0.25;
  return `M ${px} ${py} Q ${qx} ${qy} ${cx2} ${cy2}`;
}

export function useMindMapLayout(
  data: MindMapData,
  planSections: SectionPlan[],
  focusedSectionIndex: number | null = null,
) {
  return useMemo(() => {
    const nodes: MindMapNode[] = [];
    const edges: MindMapEdge[] = [];

    const totalSections = planSections.length || 5;

    // レベル0: 中心ノード
    nodes.push({
      id: "center",
      label: "Interview",
      fullLabel: "インタビュー",
      level: 0,
      parentId: null,
      sectionIndex: -1,
      status: "active",
      x: CX,
      y: CY,
    });

    // explored_topics をセクション名でインデックス化
    const exploredMap = new Map<number, (typeof data.explored_topics)[0]>();
    for (const et of data.explored_topics) {
      const idx = planSections.findIndex(
        (s) => s.theme === et.section || s.theme.startsWith(et.section),
      );
      if (idx >= 0) exploredMap.set(idx, et);
    }

    // レベル1: セクションノード（固定角度、計画順）
    for (let i = 0; i < totalSections; i++) {
      const angle =
        -Math.PI / 2 + (2 * Math.PI * i) / totalSections;
      const sx = CX + R1 * Math.cos(angle);
      const sy = CY + R1 * Math.sin(angle);
      const theme = planSections[i]?.theme ?? `Section ${i + 1}`;

      let status: NodeStatus = "unexplored";
      if (data.completed_sections.includes(i + 1)) {
        status = "completed";
      } else if (data.current_section === i + 1) {
        status = "active";
      } else if (data.current_section > i + 1) {
        status = "completed";
      } else {
        status = "upcoming";
      }

      const sectionId = `section-${i}`;
      nodes.push({
        id: sectionId,
        label: truncate(theme, 10),
        fullLabel: theme,
        level: 1,
        parentId: "center",
        sectionIndex: i,
        status,
        x: sx,
        y: sy,
      });

      edges.push({
        id: `edge-center-${i}`,
        sourceId: "center",
        targetId: sectionId,
        path: edgePath(CX, CY, sx, sy),
        isActiveBranch: status === "active",
      });

      // レベル2: トピック
      const explored = exploredMap.get(i);
      if (!explored) continue;

      const topics = explored.topics;
      const sliceWidth = (2 * Math.PI) / totalSections;
      const topicSpread = sliceWidth * 0.6;

      for (let j = 0; j < topics.length; j++) {
        const topicAngle =
          angle -
          topicSpread / 2 +
          (topicSpread * (j + 0.5)) / Math.max(topics.length, 1);
        const tx = CX + R2 * Math.cos(topicAngle);
        const ty = CY + R2 * Math.sin(topicAngle);
        const topicId = `topic-${i}-${j}`;
        const isActive = topics[j].name === data.active_topic;

        nodes.push({
          id: topicId,
          label: truncate(topics[j].name, 10),
          fullLabel: topics[j].full_name || topics[j].name,
          level: 2,
          parentId: sectionId,
          sectionIndex: i,
          status: isActive ? "active" : "completed",
          x: tx,
          y: ty,
        });

        edges.push({
          id: `edge-${sectionId}-${j}`,
          sourceId: sectionId,
          targetId: topicId,
          path: edgePath(sx, sy, tx, ty),
          isActiveBranch: isActive || status === "active",
        });

        // レベル3: サブトピック（focusedセクションのみ表示）
        const effectiveFocus = focusedSectionIndex ?? (data.current_section - 1);
        if (i !== effectiveFocus) continue;
        const subtopics = topics[j].subtopics;
        if (!subtopics || subtopics.length === 0) continue;

        const subSpread =
          (topicSpread / Math.max(topics.length, 1)) * 0.8;

        for (let k = 0; k < subtopics.length; k++) {
          const subAngle =
            topicAngle -
            subSpread / 2 +
            (subSpread * (k + 0.5)) / Math.max(subtopics.length, 1);
          const stx = CX + R3 * Math.cos(subAngle);
          const sty = CY + R3 * Math.sin(subAngle);
          const subId = `sub-${i}-${j}-${k}`;

          const { short: subShort, full: subFull } = subtopicLabels(subtopics[k]);
          nodes.push({
            id: subId,
            label: truncate(subShort, 8),
            fullLabel: subFull,
            level: 3,
            parentId: topicId,
            sectionIndex: i,
            status: "completed",
            x: stx,
            y: sty,
          });

          edges.push({
            id: `edge-${topicId}-${k}`,
            sourceId: topicId,
            targetId: subId,
            path: edgePath(tx, ty, stx, sty),
            isActiveBranch: isActive,
          });
        }
      }
    }

    return { nodes, edges };
  }, [data, planSections, focusedSectionIndex]);
}
