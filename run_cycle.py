#!/usr/bin/env python3
"""Runner Serverless 100% Gratuito (GitHub Actions Cron / Cloud Job).
Nessun server o VPS da pagare: si sveglia in cloud, scansiona i canali social,
scarica e trascrive (o usa API), monta il video animato con Remotion,
pubblica gratis via API ufficiali dirette su Facebook (5stellew), Instagram, YouTube Shorts, TikTok, X,
invia il video su Telegram e salva lo storico in state/history.json.
"""
import datetime as dt
import json
import logging
import os
from pathlib import Path

import yaml

from src.agent.brain import EditorialBrain
from src.agent.direct_free_publishers import DirectFreeMultiPublisher
from src.agent.media_pipeline import MediaPipeline
from src.agent.scout import SocialScout

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(levelname)s: %(message)s")
logger = logging.getLogger("5stellew.serverless")

ROOT = Path(__file__).resolve().parent
CONFIG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
STATE_DIR = ROOT / "state"
STATE_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = STATE_DIR / "agent_5stellew.db"
HISTORY_JSON = STATE_DIR / "history.json"


def sync_curro_folder_to_db(scout: SocialScout, media: MediaPipeline):
    """Indicizza automaticamente eventuali nuovi MP4 caricati nella cartella data/curro_archive/."""
    import sqlite3
    archive_dir = ROOT / "data" / "curro_archive"
    archive_dir.mkdir(parents=True, exist_ok=True)
    meta_file = archive_dir / "index.json"
    custom_meta = json.loads(meta_file.read_text(encoding="utf-8")) if meta_file.exists() else {}

    with sqlite3.connect(DB_PATH) as conn:
        existing = {r[0] for r in conn.execute("SELECT clip_id FROM curro_clips").fetchall()}
        for mp4 in sorted(archive_dir.glob("*.mp4")):
            cid = mp4.stem
            if cid in existing:
                continue
            dur = media._probe_duration(mp4)
            info = custom_meta.get(mp4.name, {})
            kw = info.get("keywords", cid.replace("_", " ").replace("-", " "))
            summ = info.get("summary", f"Analisi economica e politica di Giovanni Curro ({cid})")
            conn.execute(
                "INSERT INTO curro_clips VALUES (?, ?, ?, ?, ?, ?)",
                (cid, str(mp4), kw, summ, dur, dt.datetime.now().isoformat(timespec="seconds")),
            )
            logger.info("Indicizzata pillola Curro per formato Combo: %s (%.1fs)", mp4.name, dur)


def export_web_dashboard_json():
    """Esporta uno stato JSON leggero per la Dashboard Web gratuita su GitHub Pages."""
    import sqlite3
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = [dict(r) for r in conn.execute(
            "SELECT video_id, source_name, role, title, url, outlier_ratio, viral_score, status, created_at "
            "FROM processed_videos ORDER BY created_at DESC LIMIT 50"
        ).fetchall()]
    HISTORY_JSON.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")


def process_candidate(cand, brain, media, publisher, curro_archive, force_url):
    vid = cand["video_id"]
    job_dir = ROOT / "data" / "jobs" / vid
    logger.info(
        "Elaborazione candidato: %s (%s - outlier %sx)",
        cand["title"], cand["source_name"], cand["outlier_ratio"],
    )

    words = media.download_audio_and_transcribe(cand["url"], job_dir)
    if len(words) < 25:
        logger.warning("Audio troppo breve per %s, provo il candidato successivo.", vid)
        return False

    plan = brain.select_viral_cut(cand, words, curro_archive)
    score = int(plan.get("viral_score", 0))
    min_score = int(CONFIG["app"].get("min_autopilot_score", 78))

    import sqlite3
    if score < min_score and not force_url:
        logger.info("Score %s sotto soglia %s: registrato e scartato.", score, min_score)
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO processed_videos VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (vid, cand["source_name"], cand["role"], cand["title"], cand["url"],
                 cand["outlier_ratio"], score, "SKIPPED_LOW_SCORE", "",
                 json.dumps(plan.get("captions", {}), ensure_ascii=False),
                 dt.datetime.now().isoformat(timespec="seconds")),
            )
        export_web_dashboard_json()
        return True

    primary_mp4, primary_dur = media.download_and_crop_vertical(
        cand["url"], float(plan["start_sec"]), float(plan["end_sec"]), job_dir / "primary_9x16.mp4"
    )

    curro_clip, curro_dur, curro_words = None, 0.0, []
    matched_id = plan.get("matched_curro_clip_id")
    if plan.get("mode") == "combo" and matched_id:
        match = next((c for c in curro_archive if c["clip_id"] == matched_id), None)
        if match and Path(match["filepath"]).exists():
            curro_clip = Path(match["filepath"])
            curro_dur = float(match["duration_sec"])
            curro_words = media.transcribe_file(curro_clip)

    out_file = ROOT / "data" / "outputs" / f"{dt.date.today().isoformat()}_{vid}.mp4"
    media.render_remotion(
        plan, primary_mp4, primary_dur, words, curro_clip, curro_dur, curro_words, out_file
    )

    pub_results = publisher.publish_all_free(out_file, plan.get("captions", {}))
    status_label = "PUBLISHED" if any("OK" in v for v in pub_results.values()) else "RENDERED_TELEGRAM"

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO processed_videos VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (vid, cand["source_name"], cand["role"], cand["title"], cand["url"],
             cand["outlier_ratio"], score, status_label, out_file.name,
             json.dumps(plan.get("captions", {}), ensure_ascii=False),
             dt.datetime.now().isoformat(timespec="seconds")),
        )
    export_web_dashboard_json()
    logger.info("Ciclo completato con successo: %s -> %s", out_file.name, pub_results)
    return True


def process_candidates(candidates, brain, media, publisher, curro_archive, force_url):
    succeeded = False
    for cand in candidates:
        try:
            if process_candidate(cand, brain, media, publisher, curro_archive, force_url):
                succeeded = True
                break
        except Exception as exc:
            logger.warning(
                "Candidato %s (%s) saltato per %s: %s",
                cand["video_id"], cand["title"], type(exc).__name__, exc,
                exc_info=True,
            )
    if not succeeded:
        logger.error("Nessun candidato scaricabile in questo turno.")
        export_web_dashboard_json()


def main():
    CONFIG["video_engine"]["remotion_dir"] = str(ROOT / "remotion-kit")
    scout = SocialScout(DB_PATH, CONFIG)
    brain = EditorialBrain(ROOT / "src/agent/rules_5stellew.json", CONFIG)
    media = MediaPipeline(ROOT / "data/jobs", CONFIG)
    publisher = DirectFreeMultiPublisher(CONFIG)

    sync_curro_folder_to_db(scout, media)
    curro_archive = scout.list_curro_archive()

    force_url = os.environ.get("FORCE_VIDEO_URL", "").strip()
    if force_url:
        vid = force_url.split("v=")[-1].split("&")[0].split("/")[-1][:16]
        candidates = [{
            "video_id": vid,
            "source_name": os.environ.get("FORCE_SPEAKER", "MoVimento 5 Stelle"),
            "role": "leader",
            "title": "Intervento selezionato manualmente da Web",
            "url": force_url,
            "duration": 600,
            "view_count": 1000,
            "outlier_ratio": 3.0,
        }]
    else:
        candidates = scout.fetch_recent_candidates(max_per_channel=4)

    if not candidates:
        logger.info("Nessun nuovo video candidato da elaborare in questo turno.")
        export_web_dashboard_json()
        return

    process_candidates(candidates, brain, media, publisher, curro_archive, force_url)


if __name__ == "__main__":
    main()
