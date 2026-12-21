"""SocialScout autonomo a zero cookie (RSS YouTube + fallback resiliente).
Compatibile con run_cycle.py e con lo schema SQLite esistente in state/agent_5stellew.db.
"""
import logging
import re
import sqlite3
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List

logger = logging.getLogger("5stellew.scout")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "it-IT,it;q=0.9,en;q=0.8",
}


class SocialScout:
    def __init__(self, db_path: Path, config: Dict[str, Any]):
        self.db_path = Path(db_path)
        self.config = config
        self._init_db()

    def _init_db(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS processed_videos (
                    video_id TEXT PRIMARY KEY,
                    source_name TEXT,
                    role TEXT,
                    title TEXT,
                    url TEXT,
                    outlier_ratio REAL,
                    viral_score INTEGER,
                    status TEXT,
                    output_file TEXT,
                    captions_json TEXT,
                    created_at TEXT
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS curro_clips (
                    clip_id TEXT PRIMARY KEY,
                    filepath TEXT,
                    keywords TEXT,
                    summary TEXT,
                    duration_sec REAL,
                    created_at TEXT
                )
                """
            )

    def _processed_ids(self) -> set:
        try:
            with sqlite3.connect(self.db_path) as conn:
                return {r[0] for r in conn.execute("SELECT video_id FROM processed_videos").fetchall()}
        except sqlite3.OperationalError:
            return set()

    def list_curro_archive(self) -> List[Dict[str, Any]]:
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                rows = conn.execute("SELECT * FROM curro_clips").fetchall()
                return [dict(r) for r in rows]
        except sqlite3.OperationalError as exc:
            logger.warning("Archivio curro_clips non leggibile (%s), continuo senza clip locali.", exc)
            return []

    def _http_get(self, url: str, timeout: int = 15) -> str:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", errors="ignore")

    def _resolve_channel_id(self, channel_url: str) -> str:
        """Ricava il channel_id UC... dalla pagina del canale senza usare cookie."""
        base_url = channel_url.split("/shorts")[0].rstrip("/")
        if "/channel/UC" in base_url:
            return base_url.split("/channel/")[-1].split("/")[0]
        try:
            html = self._http_get(base_url)
            for pattern in (
                r'"externalId":"(UC[\w-]{20,})"',
                r'"channelId":"(UC[\w-]{20,})"',
                r'channel_id=(UC[\w-]{20,})',
            ):
                m = re.search(pattern, html)
                if m:
                    return m.group(1)
        except Exception as exc:
            logger.warning("Impossibile risolvere channel_id per %s: %s", channel_url, exc)
        return ""

    def _fetch_rss_videos(self, channel: Dict[str, Any], max_items: int) -> List[Dict[str, Any]]:
        cid = self._resolve_channel_id(channel["url"])
        if not cid:
            return []
        rss_url = f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}"
        try:
            xml_text = self._http_get(rss_url)
            root = ET.fromstring(xml_text)
        except Exception as exc:
            logger.warning("Errore lettura RSS per %s (%s): %s", channel["name"], rss_url, exc)
            return []

        ns = {
            "atom": "http://www.w3.org/2005/Atom",
            "yt": "http://www.youtube.com/xml/schemas/2015",
            "media": "http://search.yahoo.com/mrss/",
        }
        items: List[Dict[str, Any]] = []
        for entry in root.findall("atom:entry", ns)[:max_items]:
            vid_el = entry.find("yt:videoId", ns)
            title_el = entry.find("atom:title", ns)
            if vid_el is None or not vid_el.text:
                continue
            vid = vid_el.text.strip()
            title = (title_el.text or "Video senza titolo").strip() if title_el is not None else "Video"
            views = 1000
            stat = entry.find(".//media:statistics", ns)
            if stat is not None and stat.attrib.get("views"):
                try:
                    views = int(stat.attrib["views"])
                except ValueError:
                    views = 1000

            items.append({
                "video_id": vid,
                "source_name": channel["name"],
                "role": channel.get("role", "leader"),
                "title": title,
                "url": f"https://www.youtube.com/watch?v={vid}",
                "duration": 180,
                "view_count": views,
                "outlier_ratio": 2.0,
                "header_text": channel.get("header_text", f"{channel['name'].upper()} • 5 STELLE W"),
                "header_accent": channel.get("header_accent", "#F5C518"),
            })
        return items

    def fetch_recent_candidates(self, max_per_channel: int = 4) -> List[Dict[str, Any]]:
        processed = self._processed_ids()
        channels = self.config.get("sources", {}).get("youtube_channels", [])
        candidates: List[Dict[str, Any]] = []

        for ch in channels:
            try:
                found = self._fetch_rss_videos(ch, max_per_channel)
                logger.info("Canale %s: trovati %d video via RSS.", ch["name"], len(found))
                for item in found:
                    if item["video_id"] not in processed:
                        candidates.append(item)
            except Exception as exc:
                logger.warning("Salto canale %s per errore: %s", ch.get("name"), exc)

        candidates.sort(key=lambda x: x.get("view_count", 0), reverse=True)
        logger.info("Totale candidati nuovi pronti: %d", len(candidates))
        return candidates
