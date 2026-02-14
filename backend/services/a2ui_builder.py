"""A2UI v0.8 メッセージビルダー

A2UI プロトコルの JSON メッセージを構築するヘルパー関数群。
https://a2ui.org/specification/v0.8-a2ui/
"""

from __future__ import annotations


# ---------------------------------------------------------------------------
# BoundValue ヘルパー
# ---------------------------------------------------------------------------

def literal(value: str) -> dict:
    """静的文字列の BoundString を生成"""
    return {"literalString": value}


def path(data_path: str) -> dict:
    """データモデルパス参照の BoundString を生成"""
    return {"path": data_path}


# ---------------------------------------------------------------------------
# コンポーネント生成
# ---------------------------------------------------------------------------

def text(id: str, content: str, usage_hint: str = "body") -> dict:
    """Text コンポーネント"""
    return {
        "id": id,
        "component": {
            "Text": {
                "text": literal(content),
                "usageHint": usage_hint,
            }
        },
    }


def multiple_choice(
    id: str,
    label: str,
    options: list[dict],
    selections_path: str,
    max_allowed: int = 1,
) -> dict:
    """MultipleChoice コンポーネント

    options: [{"label": "表示名", "value": "値"}, ...]
    max_allowed=1 → ドロップダウン, >1 → チェックボックス
    """
    return {
        "id": id,
        "component": {
            "MultipleChoice": {
                "label": literal(label),
                "selections": path(selections_path),
                "options": [
                    {"label": literal(c["label"]), "value": c["value"]}
                    for c in options
                ],
                "maxAllowedSelections": max_allowed,
            }
        },
    }


def text_field(
    id: str,
    label: str,
    text_path: str,
    validation_regexp: str | None = None,
) -> dict:
    """TextField コンポーネント"""
    comp: dict = {
        "label": literal(label),
        "text": path(text_path),
    }
    if validation_regexp:
        comp["validationRegexp"] = validation_regexp
    return {"id": id, "component": {"TextField": comp}}


def button(
    id: str,
    label: str,
    action_name: str,
    context: list[dict] | None = None,
    primary: bool = True,
) -> dict:
    """Button コンポーネント（子 Text を自動生成）

    context: [{"key": "k", "value": {"path": "/..."}}, ...]
    """
    label_id = f"{id}-label"
    action: dict = {"name": action_name}
    if context:
        action["context"] = context
    return [
        {
            "id": id,
            "component": {
                "Button": {
                    "child": label_id,
                    "primary": primary,
                    "action": action,
                }
            },
        },
        {
            "id": label_id,
            "component": {
                "Text": {"text": literal(label)}
            },
        },
    ]


def card(id: str, child: str) -> dict:
    """Card コンポーネント（child は単一コンポーネントID）"""
    return {"id": id, "component": {"Card": {"child": child}}}


def column(id: str, children: list[str]) -> dict:
    """Column コンポーネント（縦並び）"""
    return {"id": id, "component": {"Column": {"children": {"explicitList": children}}}}


def row(id: str, children: list[str]) -> dict:
    """Row コンポーネント（横並び）"""
    return {"id": id, "component": {"Row": {"children": {"explicitList": children}}}}


def divider(id: str) -> dict:
    """Divider コンポーネント"""
    return {"id": id, "component": {"Divider": {}}}


# ---------------------------------------------------------------------------
# メッセージ生成
# ---------------------------------------------------------------------------

def surface_update(surface_id: str, components: list[dict]) -> dict:
    """surfaceUpdate メッセージ

    components は flat なリスト（button() が list を返すので flatten が必要）
    """
    flat = []
    for c in components:
        if isinstance(c, list):
            flat.extend(c)
        else:
            flat.append(c)
    return {
        "surfaceUpdate": {
            "surfaceId": surface_id,
            "components": flat,
        }
    }


def data_model_update(
    surface_id: str,
    contents: list[dict],
    data_path: str | None = None,
) -> dict:
    """dataModelUpdate メッセージ

    contents: [{"key": "k", "valueString": "v"}, ...]
    """
    msg: dict = {
        "dataModelUpdate": {
            "surfaceId": surface_id,
            "contents": contents,
        }
    }
    if data_path:
        msg["dataModelUpdate"]["path"] = data_path
    return msg


def begin_rendering(surface_id: str, root: str) -> dict:
    """beginRendering メッセージ"""
    return {
        "beginRendering": {
            "surfaceId": surface_id,
            "root": root,
        }
    }


# ---------------------------------------------------------------------------
# データモデル値ヘルパー
# ---------------------------------------------------------------------------

def dm_string(key: str, value: str) -> dict:
    return {"key": key, "valueString": value}


def dm_number(key: str, value: int | float) -> dict:
    return {"key": key, "valueNumber": value}


def dm_boolean(key: str, value: bool) -> dict:
    return {"key": key, "valueBoolean": value}


def dm_map(key: str, children: list[dict]) -> dict:
    return {"key": key, "valueMap": children}
