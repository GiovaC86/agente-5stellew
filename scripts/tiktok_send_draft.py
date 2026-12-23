#!/usr/bin/env python3
"""Invia il reel montato alla inbox TikTok come bozza. Non pubblica mai."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.agent.tiktok_publisher import TikTokContentPostingClient, TikTokPublishError  # noqa: E402

REQUIRED = (
    "TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET", "TIKTOK_REFRESH_TOKEN", "TIKTOK_REFRESH_TOKEN_STORE_TOKEN",
)


def main() -> int:
    try:
        videos = sorted((ROOT / "data" / "outputs").glob("*.mp4"))
        if len(videos) != 1:
            raise TikTokPublishError(f"Atteso un solo reel da inviare, trovati: {len(videos)}")
        values = [os.environ.get(name, "").strip() for name in REQUIRED]
        missing = [name for name, value in zip(REQUIRED, values) if not value]
        if missing:
            raise TikTokPublishError(
                f"Secrets mancanti su GitHub: {', '.join(missing)}. Esegui prima il collegamento dell'account TikTok"
            )
        client = TikTokContentPostingClient(*values, repository=os.environ["GITHUB_REPOSITORY"])
        status = client.publish_video(videos[0], "", mode="draft")
    except TikTokPublishError as exc:
        print(f"::error::Bozza TikTok non inviata: {exc}")
        return 1
    if status == "DRAFT_SENT_TO_INBOX":
        print("::notice::Bozza arrivata nella inbox TikTok: aprila dalle notifiche dell'app per completarla.")
    else:
        print("::warning::Video caricato, TikTok lo sta ancora elaborando: controlla le notifiche dell'app tra poco.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
