"""
MP4インタビュー動画のトランスクリプト作成スクリプト

Google Cloud Speech-to-Text V2 API (BatchRecognize + Chirp 2) を使用して、
日本語インタビュー動画から文字起こしを行い、.txtファイルとして保存する。

事前準備:
  1. GCPプロジェクト作成・課金有効化・API有効化
  2. サービスアカウント作成・キーJSON取得
  3. 環境変数 GOOGLE_APPLICATION_CREDENTIALS を設定
  4. GCSバケット作成
  5. pip install google-cloud-speech google-cloud-storage
"""

import os
import subprocess
import sys
from pathlib import Path

from google.cloud import storage
from google.cloud.speech_v2 import SpeechClient
from google.cloud.speech_v2.types import cloud_speech
from google.api_core.client_options import ClientOptions
from google.oauth2 import service_account

# ============================================================
# 設定 - 必要に応じて変更してください
# ============================================================
PROJECT_ID = "interview-transcription-2026"  # GCPプロジェクトID
GCS_BUCKET = "interview-audio-temp-2026"     # GCSバケット名
REGION = "us-central1"
MODEL = "chirp_2"
LANGUAGE_CODE = "ja-JP"
FFMPEG_PATH = r"C:\ffmpeg-master-latest-win64-gpl-shared\bin\ffmpeg.exe"
TIMEOUT_SECONDS = 600  # BatchRecognizeのタイムアウト（長い動画は増やす）
SERVICE_ACCOUNT_KEY = Path(r"c:\Users\nom40\Documents\Product\InterviewAI\service-account-key.json")

VIDEO_DIR = Path(r"c:\Users\nom40\Documents\Product\InterviewAI\video")

# サービスアカウント認証情報を明示的にロード
CREDENTIALS = service_account.Credentials.from_service_account_file(
    str(SERVICE_ACCOUNT_KEY),
    scopes=["https://www.googleapis.com/auth/cloud-platform"],
)


def discover_videos() -> list[Path]:
    """videoフォルダ内のMP4ファイルを再帰的に検索する。"""
    videos = sorted(VIDEO_DIR.rglob("*.mp4"))
    if not videos:
        print("MP4ファイルが見つかりませんでした。")
        sys.exit(1)
    return videos


def extract_audio(video_path: Path) -> Path:
    """FFmpegでMP4から音声を抽出し、mono 16kHz WAVに変換する。"""
    wav_path = video_path.with_suffix(".wav")
    cmd = [
        FFMPEG_PATH,
        "-i", str(video_path),
        "-vn",                   # 映像なし
        "-acodec", "pcm_s16le",  # 16-bit PCM
        "-ar", "16000",          # 16kHz
        "-ac", "1",              # モノラル
        "-y",                    # 上書き
        str(wav_path),
    ]
    print(f"  音声抽出中: {video_path.name} -> {wav_path.name}")
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg エラー:\n{result.stderr}")
    size_mb = wav_path.stat().st_size / 1024 / 1024
    print(f"  音声抽出完了: {wav_path.name} ({size_mb:.1f} MB)")
    return wav_path


def upload_to_gcs(local_path: Path, bucket_name: str) -> str:
    """ファイルをGCSにアップロードし、gs:// URIを返す。"""
    storage_client = storage.Client(credentials=CREDENTIALS, project=PROJECT_ID)
    bucket = storage_client.bucket(bucket_name)
    # 日本語パスのエンコーディング問題を回避するため、ASCII名を使用
    blob_name = f"audio/{local_path.stem}_{hash(str(local_path)) & 0xFFFFFFFF}.wav"
    blob = bucket.blob(blob_name)

    print(f"  GCSアップロード中: gs://{bucket_name}/{blob_name} ...")
    blob.upload_from_filename(str(local_path))
    gcs_uri = f"gs://{bucket_name}/{blob_name}"
    print(f"  アップロード完了: {gcs_uri}")
    return gcs_uri


def transcribe_audio(gcs_uri: str) -> str:
    """Speech-to-Text V2 BatchRecognize APIでトランスクリプトを取得する。"""
    client = SpeechClient(
        credentials=CREDENTIALS,
        client_options=ClientOptions(
            api_endpoint=f"{REGION}-speech.googleapis.com",
        ),
    )

    config = cloud_speech.RecognitionConfig(
        auto_decoding_config=cloud_speech.AutoDetectDecodingConfig(),
        language_codes=[LANGUAGE_CODE],
        model=MODEL,
        features=cloud_speech.RecognitionFeatures(
            enable_automatic_punctuation=True,
        ),
    )

    file_metadata = cloud_speech.BatchRecognizeFileMetadata(uri=gcs_uri)

    request = cloud_speech.BatchRecognizeRequest(
        recognizer=f"projects/{PROJECT_ID}/locations/{REGION}/recognizers/_",
        config=config,
        files=[file_metadata],
        recognition_output_config=cloud_speech.RecognitionOutputConfig(
            inline_response_config=cloud_speech.InlineOutputConfig(),
        ),
    )

    print("  文字起こしジョブ送信中...")
    operation = client.batch_recognize(request=request)

    print(f"  文字起こし処理中（最大{TIMEOUT_SECONDS}秒待機）...")
    response = operation.result(timeout=TIMEOUT_SECONDS)

    # トランスクリプトテキストの抽出
    transcript_parts = []
    file_result = response.results[gcs_uri]
    for result in file_result.transcript.results:
        if result.alternatives:
            transcript_parts.append(result.alternatives[0].transcript)

    full_transcript = "\n".join(transcript_parts)
    print(f"  文字起こし完了: {len(full_transcript)} 文字")
    return full_transcript


def save_transcript(video_path: Path, transcript: str) -> Path:
    """トランスクリプトを.txtファイルとして動画と同じフォルダに保存する。"""
    txt_path = video_path.with_suffix(".txt")
    txt_path.write_text(transcript, encoding="utf-8")
    print(f"  保存完了: {txt_path}")
    return txt_path


def cleanup_gcs(gcs_uri: str, bucket_name: str):
    """GCSからアップロードした音声ファイルを削除する。"""
    storage_client = storage.Client(credentials=CREDENTIALS, project=PROJECT_ID)
    bucket = storage_client.bucket(bucket_name)
    blob_name = gcs_uri.replace(f"gs://{bucket_name}/", "")
    blob = bucket.blob(blob_name)
    blob.delete()
    print(f"  GCSクリーンアップ: {gcs_uri}")


def cleanup_wav(wav_path: Path):
    """一時的なローカルWAVファイルを削除する。"""
    if wav_path.exists():
        wav_path.unlink()
        print(f"  WAV削除: {wav_path.name}")


def main():
    videos = discover_videos()

    print(f"{'=' * 60}")
    print(f"トランスクリプト作成: {len(videos)} 件の動画")
    print(f"{'=' * 60}")
    for i, vf in enumerate(videos, 1):
        print(f"  {i}. {vf.name} ({vf.stat().st_size / 1024 / 1024:.0f} MB)")
    print()

    results = {}
    for i, video_path in enumerate(videos, 1):
        print(f"\n{'=' * 60}")
        print(f"[{i}/{len(videos)}] {video_path.name}")
        print(f"{'=' * 60}")

        wav_path = None
        gcs_uri = None
        try:
            wav_path = extract_audio(video_path)
            gcs_uri = upload_to_gcs(wav_path, GCS_BUCKET)
            transcript = transcribe_audio(gcs_uri)
            txt_path = save_transcript(video_path, transcript)
            results[video_path.name] = ("成功", str(txt_path))
        except Exception as e:
            print(f"  エラー: {e}")
            results[video_path.name] = ("失敗", str(e))
        finally:
            if gcs_uri:
                try:
                    cleanup_gcs(gcs_uri, GCS_BUCKET)
                except Exception:
                    pass
            if wav_path:
                cleanup_wav(wav_path)

    # サマリー
    print(f"\n\n{'=' * 60}")
    print("結果サマリー")
    print(f"{'=' * 60}")
    for name, (status, detail) in results.items():
        print(f"  [{status}] {name}")
        if status == "成功":
            print(f"         -> {detail}")
        else:
            print(f"         エラー: {detail}")


if __name__ == "__main__":
    main()
