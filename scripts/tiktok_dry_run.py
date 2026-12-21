#!/usr/bin/env python3
"""Preview the pipeline-rendered 9:16 MP4 upload; this CLI never mounts or calls APIs."""

import argparse
import json
from pathlib import Path

DEFAULT_CHUNK_SIZE = 10 * 1024 * 1024
MIN_CHUNK_SIZE = 5 * 1024 * 1024
MAX_CHUNK_SIZE = 64 * 1024 * 1024


def build_preview(
    video_path: Path,
    scope: str,
    caption: str,
    privacy_level: str,
    chunk_size: int,
) -> dict:
    if not video_path.is_file():
        raise ValueError(f"File non trovato: {video_path}")
    if video_path.suffix.lower() != ".mp4":
        raise ValueError("Il file deve avere estensione .mp4")
    if chunk_size <= 0 or chunk_size > MAX_CHUNK_SIZE:
        raise ValueError(f"chunk-size deve essere compreso tra 1 e {MAX_CHUNK_SIZE} byte")

    video_size = video_path.stat().st_size
    if video_size <= 0:
        raise ValueError("Il file MP4 è vuoto")
    if video_size >= MIN_CHUNK_SIZE and chunk_size < MIN_CHUNK_SIZE:
        raise ValueError(f"Per video di almeno 5 MiB, chunk-size deve essere almeno {MIN_CHUNK_SIZE} byte")

    effective_chunk_size = min(chunk_size, video_size)
    chunk_count = video_size // effective_chunk_size
    if chunk_count > 1000:
        raise ValueError("Il piano supererebbe il limite di 1.000 chunk")
    chunks = []
    for index in range(chunk_count):
        offset = index * effective_chunk_size
        chunks.append({
            "index": index + 1,
            "offset_bytes": offset,
            "size_bytes": (
                video_size - offset
                if index == chunk_count - 1
                else effective_chunk_size
            ),
        })

    direct_publish = scope == "video.publish"
    payload = {
        "source_info": {
            "source": "FILE_UPLOAD",
            "video_size": video_size,
            "chunk_size": effective_chunk_size,
            "total_chunk_count": chunk_count,
        }
    }
    if direct_publish:
        payload["post_info"] = {
            "title": caption,
            "privacy_level": privacy_level,
            "brand_content_toggle": False,
            "brand_organic_toggle": False,
        }

    return {
        "dry_run": True,
        "network_requests_made": 0,
        "credentials_included": False,
        "file": {
            "name": video_path.name,
            "size_bytes": video_size,
            "mime_type": "video/mp4",
        },
        "scope": scope,
        "endpoint_preview": (
            "POST https://open.tiktokapis.com/v2/post/publish/video/init/"
            if direct_publish
            else "POST https://open.tiktokapis.com/v2/post/publish/inbox/video/init/"
        ),
        "payload_preview": payload,
        "chunks_preview": chunks,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Mostra payload e chunk dell'MP4 9:16 generato dalla pipeline; "
            "non monta video e non chiama API TikTok."
        )
    )
    parser.add_argument("video", type=Path, help="Percorso a un MP4 locale")
    parser.add_argument(
        "--scope",
        choices=("video.upload", "video.publish"),
        default="video.upload",
        help="Flusso da mostrare nella preview (default: video.upload)",
    )
    parser.add_argument("--caption", default="", help="Didascalia dimostrativa")
    parser.add_argument(
        "--privacy-level",
        choices=("SELF_ONLY", "PUBLIC_TO_EVERYONE"),
        default="SELF_ONLY",
        help="Livello privacy mostrato nella preview",
    )
    parser.add_argument(
        "--chunk-size",
        type=int,
        default=DEFAULT_CHUNK_SIZE,
        help=f"Dimensione chunk in byte (default: {DEFAULT_CHUNK_SIZE})",
    )
    args = parser.parse_args()

    try:
        preview = build_preview(
            args.video,
            args.scope,
            args.caption,
            args.privacy_level,
            args.chunk_size,
        )
    except ValueError as exc:
        parser.error(str(exc))

    print(json.dumps(preview, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
