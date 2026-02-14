"use client";

import { useState, useCallback, useRef } from "react";
import { fetchAPI } from "@/lib/api";
import { streamInterview } from "@/lib/interview-stream";
import type {
  Message,
  MindMapData,
  SectionPlan,
} from "@/lib/types/interview";

const INITIAL_MINDMAP: MindMapData = {
  current_section: 1,
  explored_topics: [],
  active_topic: "",
  completed_sections: [],
  progress_percent: 0,
};

interface StartResponse {
  session_id: string;
  person_index: number;
  first_message: string;
  plan_sections: SectionPlan[];
  mindmap_data: MindMapData;
}

interface ProgressResponse {
  plan_sections: SectionPlan[];
  mindmap_data: MindMapData;
}

export function useInterviewState(sessionId: string, personIndex: number = 0) {
  const [sections, setSections] = useState<SectionPlan[]>([]);
  const [mindMapData, setMindMapData] = useState<MindMapData>(INITIAL_MINDMAP);
  const [messages, setMessages] = useState<Message[]>([]);
  const [currentQuestion, setCurrentQuestion] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [started, setStarted] = useState(false);
  const [starting, setStarting] = useState(false);
  const [ending, setEnding] = useState(false);
  const abortRef = useRef<AbortController | null>(null);

  /** インタビュー開始 */
  const startInterview = useCallback(async () => {
    setStarting(true);
    try {
      const res = await fetchAPI<StartResponse>("/interview/start", {
        method: "POST",
        body: JSON.stringify({
          session_id: sessionId,
          person_index: personIndex,
        }),
      });

      setSections(res.plan_sections);
      setMindMapData(res.mindmap_data);
      setCurrentQuestion(res.first_message);
      setMessages([{
        role: "assistant",
        content: res.first_message,
      }]);
      setStarted(true);
    } finally {
      setStarting(false);
    }
  }, [sessionId, personIndex]);

  /** 既存セッションの状態を復元 */
  const restoreProgress = useCallback(async () => {
    try {
      const sessionRes = await fetchAPI<{
        session_id: string;
        phase: string;
        plan: { sections: SectionPlan[] } | null;
        interview_history: Message[];
        interviews?: Record<
          string,
          {
            person_index: number;
            status: string;
            interview_history: Message[];
          }
        >;
      }>(`/interview/${sessionId}`);

      if (sessionRes.phase !== "interview" && sessionRes.phase !== "completed") return;

      // マルチパーソンの場合は per-person history を使う
      const interviews = sessionRes.interviews;
      let history: Message[];
      if (interviews && interviews[String(personIndex)]) {
        const iv = interviews[String(personIndex)];
        history = iv.interview_history;
        // not_started の場合は復元しない
        if (iv.status === "not_started") return;
      } else {
        history = sessionRes.interview_history;
      }

      if (history.length > 0) {
        setMessages(history);
        const lastAssistant = [...history]
          .reverse()
          .find((m) => m.role === "assistant");
        if (lastAssistant) setCurrentQuestion(lastAssistant.content);
        setStarted(true);

        const progressRes = await fetchAPI<ProgressResponse>(
          `/interview/${sessionId}/progress?person_index=${personIndex}`,
        );
        setSections(progressRes.plan_sections);
        setMindMapData(progressRes.mindmap_data);
      }
    } catch {
      // セッションが見つからない場合は何もしない
    }
  }, [sessionId, personIndex]);

  /** メッセージ送信 */
  const sendMessage = useCallback(
    (text: string) => {
      if (!text.trim() || isStreaming) return;

      const userMsg: Message = { role: "user", content: text };
      setMessages((prev) => [...prev, userMsg]);
      setIsStreaming(true);
      setCurrentQuestion("");

      let assistantContent = "";
      setMessages((prev) => [...prev, { role: "assistant", content: "" }]);

      const controller = streamInterview(
        "/interview/chat",
        {
          session_id: sessionId,
          message: text,
          person_index: personIndex,
        },
        // onChunk
        (chunk) => {
          assistantContent += chunk;
          setCurrentQuestion(assistantContent);
          setMessages((prev) => {
            const updated = [...prev];
            updated[updated.length - 1] = {
              role: "assistant",
              content: assistantContent,
            };
            return updated;
          });
        },
        // onDone
        (fullText) => {
          setCurrentQuestion(fullText);
          setMessages((prev) => {
            const updated = [...prev];
            updated[updated.length - 1] = {
              role: "assistant",
              content: fullText,
            };
            return updated;
          });
          setIsStreaming(false);
        },
        // onMindMap
        (data) => {
          setMindMapData(data);
        },
      );

      abortRef.current = controller;
    },
    [sessionId, personIndex, isStreaming],
  );

  return {
    sections,
    mindMapData,
    messages,
    currentQuestion,
    isStreaming,
    started,
    starting,
    ending,
    setEnding,
    startInterview,
    restoreProgress,
    sendMessage,
  };
}
