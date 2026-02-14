/** Phase 2 インタビュー関連の型定義 */

export interface SubtopicInfo {
  short: string;
  full: string;
}

export interface ExploredTopic {
  name: string;
  full_name?: string;
  subtopics: (string | SubtopicInfo)[];
}

export interface ExploredSection {
  section: string;
  topics: ExploredTopic[];
}

export interface MindMapData {
  current_section: number;
  explored_topics: ExploredSection[];
  active_topic: string;
  completed_sections: number[];
  progress_percent: number;
}

export interface SectionPlan {
  theme: string;
  question_count: number;
  duration_min: number;
}

export interface Message {
  role: "user" | "assistant";
  content: string;
}

/** マルチパーソン: 各インタビュイーの進捗状態 */
export type PersonStatus = "not_started" | "in_progress" | "completed";

export interface PersonInterviewStatus {
  index: number;
  name: string;
  department: string;
  role: string;
  status: PersonStatus;
  message_count: number;
}

export interface InterviewHubData {
  session_id: string;
  people: PersonInterviewStatus[];
  all_completed: boolean;
  current_person_index: number | null;
  phase: "interview" | "completed";
  has_article: boolean;
}

/** マインドマップノードの状態 */
export type NodeStatus = "active" | "completed" | "upcoming" | "unexplored";

/** レイアウト計算後のノード */
export interface MindMapNode {
  id: string;
  label: string;
  fullLabel: string;
  level: 0 | 1 | 2 | 3;
  parentId: string | null;
  sectionIndex: number;
  status: NodeStatus;
  x: number;
  y: number;
}

/** レイアウト計算後のエッジ */
export interface MindMapEdge {
  id: string;
  sourceId: string;
  targetId: string;
  path: string;
  isActiveBranch: boolean;
}
