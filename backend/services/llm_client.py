"""Azure OpenAI クライアント（SSEストリーミング対応）"""

from __future__ import annotations

import json
import logging
from typing import AsyncGenerator

from openai import AsyncAzureOpenAI

from backend.config import get_settings


def _build_client() -> AsyncAzureOpenAI:
    s = get_settings()
    return AsyncAzureOpenAI(
        azure_endpoint=s.azure_openai_endpoint,
        api_key=s.azure_openai_api_key,
        api_version=s.azure_openai_api_version,
    )


_client: AsyncAzureOpenAI | None = None


def get_client() -> AsyncAzureOpenAI:
    global _client
    if _client is None:
        _client = _build_client()
    return _client


async def chat_completion(
    messages: list[dict],
    *,
    temperature: float = 0.7,
    max_completion_tokens: int = 4096,
) -> str:
    """非ストリーミングでチャット応答を取得"""
    client = get_client()
    s = get_settings()
    response = await client.chat.completions.create(
        model=s.azure_openai_deployment,
        messages=messages,
        temperature=temperature,
        max_completion_tokens=max_completion_tokens,
    )
    return response.choices[0].message.content or ""


logger = logging.getLogger(__name__)


async def classify_topics(
    plan_sections: list[dict],
    interview_history: list[dict],
) -> dict:
    """インタビュー会話からトピックツリーを分類する軽量コール"""
    from backend.prompts.topic_classifier import build_topic_classify_prompt

    messages = build_topic_classify_prompt(plan_sections, interview_history)
    raw = await chat_completion(
        messages,
        temperature=0,
    )

    # JSON部分を抽出（LLMが余計なテキストを付けた場合のフォールバック）
    try:
        # まずそのままパース
        return json.loads(raw)
    except json.JSONDecodeError:
        # ```json ... ``` で囲まれている場合
        import re
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass
    # パース失敗時のデフォルト
    logger.warning("Failed to parse topic classification: %s", raw[:200])
    return {
        "current_section": 1,
        "explored_topics": [],
        "active_topic": "",
        "completed_sections": [],
        "progress_percent": 0,
    }


async def chat_completion_stream(
    messages: list[dict],
    *,
    temperature: float = 0.7,
    max_completion_tokens: int = 4096,
) -> AsyncGenerator[str, None]:
    """SSEストリーミングでチャット応答を取得。各チャンクをyieldする"""
    client = get_client()
    s = get_settings()
    stream = await client.chat.completions.create(
        model=s.azure_openai_deployment,
        messages=messages,
        temperature=temperature,
        max_completion_tokens=max_completion_tokens,
        stream=True,
    )
    async for chunk in stream:
        if chunk.choices and chunk.choices[0].delta.content:
            yield chunk.choices[0].delta.content
