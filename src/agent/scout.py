"""Modulo 1: Radar Social & Outlier Detector (Zero Token LLM).
Scansiona i canali YouTube/social di Conte, M5S e Giovanni Curro,
calcola la velocita di crescita (Outlier Score) ed evita duplicati tramite SQLite.
"""
import datetime as dt
import json
import logging
import sqlite3
import subprocess
from pathlib import Path
from typing import Dict, List

logger = logging.getLogger("5stellew.scout")


class SocialScout:
    def __init__(self, db_path: Path, config: dict):
        self.db_path = db_path
        self.config = config
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS processed_videos (
                    video_id TEXT PRIMARY KEY,
                    source_name TEXT,
                    role TEXT,
                    title TEXT,
                    url TEXT,
                    outlier_ratio REAL,
                    viral_score INTEGER,
                    status TEXT,
                    output_path TEXT,
                    captions_json TEXT,
                    created_at TEXT
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS curro_clips (
                    clip_id TEXT PRIMARY KEY,
                    filepath TEXT,
                    topic_keywords TEXT,
                    transcript_summary TEXT,
                    duration_sec REAL,
                    added_at TEXT
                )
            """)

    def is_processed(self, video_id: str) -> bool:
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT 1 FROM processed_videos WHERE video_id = ?", (video_id,)
            ).fetchone()
            return row is not None

    def fetch_recent_candidates(self, max_per_channel: int = 5) -> List[Dict]:
        """Estrae gli ultimi video pubblici con yt-dlp e calcola l'Outlier Ratio."""
        candidates = []
        channels = self.config.get("sources", {}).get("youtube_channels", [])

        for ch in channels:
            cmd = [
                "yt-dlp",
                "--flat-playlist",
                "--playlist-end", str(max_per_channel),
                "--dump-json",
                ch["url"],
            ]
            try:
                res = subprocess.run(cmd, capture_output=True, text=True, timeout=45, check=False)
                for line in res.stdout.strip().splitlines():
                    if not line.strip():
                        continue
                    meta = json.loads(line)
                    vid = meta.get("id")
                    if not vid or self.is_processed(vid):
                        continue

                    vid_url = f"https://www.youtube.com/watch?v={vid}"
                    full_meta = self._fetch_video_details(vid_url)
                    if not full_meta:
                        continue

                    duration = full_meta.get("duration") or 0
                    if duration < 25 or duration > 7200:
                        continue

                    outlier = self._compute_outlier_ratio(full_meta, ch.get("baseline_views_per_hour", 200))
                    candidates.append({
                        "video_id": vid,
                        "source_name": ch["name"],
                        "role": ch["role"],
                        "title": full_meta.get("title", ""),
                        "url": vid_url,
                        "duration": duration,
                        "view_count": full_meta.get("view_count", 0),
                        "outlier_ratio": round(outlier, 2),
                    })
            except Exception as exc:
                logger.warning("Errore scansione canale %s: %s", ch["name"], exc)

        candidates.sort(key=lambda x: (x["role"] == "curro", x["outlier_ratio"]), reverse=True)
        return candidates

    def _fetch_video_details(self, url: str) -> Dict:
        cmd = ["yt-dlp", "--dump-json", "--no-playlist", "--skip-download", url]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=False)
        if res.returncode != 0 or not res.stdout.strip():
            return {}
        return json.loads(res.stdout.splitlines()[0])

    def _compute_outlier_ratio(self, meta: Dict, baseline_vph: float) -> float:
        views = float(meta.get("view_count") or 0)
        ts = meta.get("timestamp") or meta.get("release_timestamp")
        if not ts:
            return 1.0
        published = dt.datetime.fromtimestamp(ts, tz=dt.timezone.utc)
        hours = max(1.0, (dt.datetime.now(dt.timezone.utc) - published).total_seconds() / 3600.0)
        if hours > 96:
            return 0.2
        vph = views / hours
        return vph / max(1.0, baseline_vph)

    def list_curro_archive(self) -> List[Dict]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("SELECT * FROM curro_clips ORDER BY added_at DESC LIMIT 40").fetchall()
            return [dict(r) for r in rows]
