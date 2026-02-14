/**
 * A2UI SSE ストリーミングクライアント
 *
 * バックエンドの A2UI エンドポイントからSSEでメッセージを受信し、
 * A2UIMessage として返す。既存の streamChat() と同等のパターン。
 */

import type { A2UIMessage } from "@a2ui-sdk/react/0.8";

const API_BASE = "http://localhost:8000/api";

export interface A2UIDoneEvent {
  step: number;
  total_steps: number;
  completed?: boolean;
  session_id?: string;
}

/**
 * A2UI SSEストリームに接続し、メッセージを逐次処理する
 */
export function streamA2UI(
  path: string,
  body: Record<string, unknown>,
  onMessage: (msg: A2UIMessage) => void,
  onDone: (data: A2UIDoneEvent) => void,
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
              if (currentEvent === "a2ui") {
                onMessage(data as A2UIMessage);
              } else if (currentEvent === "done") {
                onDone(data as A2UIDoneEvent);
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
        // cleanup時のabortは無視
        return;
      }
      console.error("A2UI stream error:", err);
    });

  return controller;
}
