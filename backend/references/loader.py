"""既存インタビューデータのローダー

video/ フォルダから既存のトランスクリプト(.txt)と記事リンク(.url)を読み込む。
"""

from __future__ import annotations

from pathlib import Path

from backend.config import VIDEO_DIR


def _read_text_file(path: Path) -> str:
    """テキストファイルをUTF-8で読み込む。BOM対応"""
    for enc in ("utf-8-sig", "utf-8", "cp932", "shift_jis"):
        try:
            return path.read_text(encoding=enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return ""


def _read_url_file(path: Path) -> str:
    """Windowsの.urlファイルからURLを抽出する"""
    text = _read_text_file(path)
    for line in text.splitlines():
        if line.startswith("URL="):
            return line[4:].strip()
    return ""


def load_all_references() -> list[dict]:
    """video/ フォルダ内の全インタビューデータを読み込む

    Returns:
        [
            {
                "title": "フォルダ名（記事タイトル）",
                "transcript": "トランスクリプト全文",
                "article_url": "Wantedly記事URL",
                "video_path": "動画ファイルパス",
            },
            ...
        ]
    """
    results = []
    if not VIDEO_DIR.exists():
        return results

    for folder in sorted(VIDEO_DIR.iterdir()):
        if not folder.is_dir():
            continue

        entry: dict = {
            "title": folder.name,
            "transcript": "",
            "article_url": "",
            "video_path": "",
        }

        for f in folder.iterdir():
            if f.suffix == ".txt":
                entry["transcript"] = _read_text_file(f)
            elif f.suffix == ".url":
                entry["article_url"] = _read_url_file(f)
            elif f.suffix == ".mp4":
                entry["video_path"] = str(f)

        if entry["transcript"]:
            results.append(entry)

    return results


def load_transcripts_for_prompt(max_chars: int = 3000) -> str:
    """プロンプトに注入する用の参考トランスクリプト抜粋を返す

    全トランスクリプトから冒頭部分を抽出し、
    質問パターンの参考として使えるようにする。
    """
    refs = load_all_references()
    parts = []
    per_ref = max_chars // max(len(refs), 1)

    for ref in refs:
        transcript = ref["transcript"]
        if len(transcript) > per_ref:
            transcript = transcript[:per_ref] + "..."
        parts.append(f"【{ref['title'][:40]}】\n{transcript}")

    return "\n\n---\n\n".join(parts)
