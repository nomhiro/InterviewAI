/**
 * 記事生成用 SSE ストリーミングクライアント
 *
 * 以下の2イベントタイプを処理する:
 * - progress: 生成ステップの進捗
 * - done: 生成完了
 */

const API_BASE = "http://localhost:8000/api";

export interface GenerationProgress {
  step: number;
  total_steps: number;
  label: string;
}

export function streamGeneration(
  sessionId: string,
  onProgress: (progress: GenerationProgress) => void,
  onDone: (sessionId: string) => void,
  onError?: (error: Error) => void,
): AbortController {
  const controller = new AbortController();

  fetch(`${API_BASE}/generation/generate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId }),
    signal: controller.signal,
  })
    .then(async (res) => {
      if (!res.ok) {
        const text = await res.text().catch(() => "Unknown error");
        throw new Error(text);
      }
      if (!res.body) return;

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
              if (currentEvent === "progress") {
                onProgress(data as GenerationProgress);
              } else if (currentEvent === "done") {
                onDone(data.session_id);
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
      console.error("Generation stream error:", err);
      onError?.(err instanceof Error ? err : new Error(String(err)));
    });

  return controller;
}

/**
 * 記事再生成用 SSE ストリーミングクライアント
 */
export function streamRegeneration(
  sessionId: string,
  onProgress: (progress: GenerationProgress) => void,
  onDone: (sessionId: string) => void,
  onError?: (error: Error) => void,
): AbortController {
  const controller = new AbortController();

  fetch(`${API_BASE}/generation/${sessionId}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId }),
    signal: controller.signal,
  })
    .then(async (res) => {
      if (!res.ok) {
        const text = await res.text().catch(() => "Unknown error");
        throw new Error(text);
      }
      if (!res.body) return;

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
              if (currentEvent === "progress") {
                onProgress(data as GenerationProgress);
              } else if (currentEvent === "done") {
                onDone(data.session_id);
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
      console.error("Regeneration stream error:", err);
      onError?.(err instanceof Error ? err : new Error(String(err)));
    });

  return controller;
}
