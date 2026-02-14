/**
 * Phase 2 インタビュー用 SSE ストリーミングクライアント
 *
 * 以下の3イベントタイプを処理する:
 * - message: チャンクテキスト
 * - done: 完了テキスト
 * - mindmap: マインドマップメタデータ
 */

import type { MindMapData } from "@/lib/types/interview";

const API_BASE = "http://localhost:8000/api";

export function streamInterview(
  path: string,
  body: Record<string, unknown>,
  onChunk: (text: string) => void,
  onDone: (fullText: string) => void,
  onMindMap: (data: MindMapData) => void,
): AbortController {
  const controller = new AbortController();

  fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal: controller.signal,
  })
    .then(async (res) => {
      if (!res.ok || !res.body) return;
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let currentEvent = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() || "";

        for (const line of lines) {
          if (line.startsWith("event:")) {
            currentEvent = line.slice(6).trim();
          } else if (line.startsWith("data:")) {
            const dataStr = line.slice(5).trim();
            if (!dataStr) continue;
            try {
              const data = JSON.parse(dataStr);
              if (currentEvent === "message" && data.content) {
                onChunk(data.content);
              } else if (currentEvent === "done" && data.full_content) {
                onDone(data.full_content);
              } else if (currentEvent === "mindmap") {
                onMindMap(data as MindMapData);
              }
            } catch {
              // skip malformed JSON
            }
          }
        }
      }
    })
    .catch((err) => {
      if (err instanceof DOMException && err.name === "AbortError") {
        return;
      }
      console.error("Interview stream error:", err);
    });

  return controller;
}
