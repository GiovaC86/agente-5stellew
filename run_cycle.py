#!/usr/bin/env python3
"""Runner serverless (GitHub Actions, avvio manuale).
Con LOCAL_VIDEO monta un file video dell'operatore con Remotion, senza scaricare nulla.
La pubblicazione (Facebook, YouTube, Instagram, Telegram, TikTok) avviene solo con PUBLISH_ENABLED=true.
Se non viene prodotto alcun MP4 il processo termina con errore.
"""
import datetime as dt
import json
import logging
import os
import re
import shutil
import subprocess
import sys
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
OUTPUT_DIR = ROOT / "data" / "outputs"
VIDEO_EXTENSIONS = {".mp4", ".mov", ".m4v"}
# Un file dell'operatore fino a questa durata viene montato per intero.
MAX_FULL_CLIP_SEC = 65.0
# La chiusura "SEGUI LA PAGINA" copre gli ultimi 2,8 secondi del video.
OUTRO_SEC = 2.8


def publishing_enabled() -> bool:
    """La pubblicazione richiede un consenso esplicito a ogni esecuzione."""
    return os.environ.get("PUBLISH_ENABLED", "").strip().lower() == "true"


def publish_or_hold(publisher, out_file: Path, captions: dict) -> tuple[dict, str]:
    """Pubblica solo se abilitato; restituisce esiti ed etichetta per lo storico."""
    if not publishing_enabled():
        logger.info("Pubblicazione disattivata: il video resta solo come Artifact.")
        return {}, "RENDERED_ONLY"
    results = publisher.publish_all_free(out_file, captions)
    published = any("OK" in v for k, v in results.items() if k != "telegram_package")
    return results, "PUBLISHED" if published else "RENDERED_TELEGRAM"


def write_captions(out_file: Path, captions: dict) -> None:
    """Affianca al video le didascalie pronte da copiare."""
    text = "\n\n".join(f"=== {name.upper()} ===\n{value}" for name, value in captions.items())
    out_file.with_suffix(".txt").write_text(text + "\n", encoding="utf-8")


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

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    out_file = OUTPUT_DIR / f"{dt.date.today().isoformat()}_{vid}.mp4"
    media.render_remotion(
        plan, primary_mp4, primary_dur, words, curro_clip, curro_dur, curro_words, out_file
    )

    write_captions(out_file, plan.get("captions", {}))
    pub_results, status_label = publish_or_hold(publisher, out_file, plan.get("captions", {}))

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


def normalize_cut(plan: dict, duration: float) -> dict:
    """Riporta il taglio proposto dall'IA dentro la durata reale del file."""
    if duration <= MAX_FULL_CLIP_SEC:
        start, end = 0.0, duration
    else:
        start = min(max(0.0, float(plan["start_sec"])), duration)
        end = min(float(plan["end_sec"]), duration)
        if end - start < 5.0:
            raise ValueError(f"Taglio non valido proposto dall'IA: {start:.1f}-{end:.1f}s")
    return {**plan, "mode": "single", "matched_curro_clip_id": None, "start_sec": start, "end_sec": end}


def make_room_for_outro(clip: Path, duration: float, speech_end: float) -> tuple[Path, float]:
    """Prolunga l'ultimo fotogramma, in silenzio, se la chiusura coprirebbe il parlato."""
    target = round(speech_end + 0.2 + OUTRO_SEC, 2)
    if target <= duration:
        return clip, duration
    extended = clip.with_name(f"{clip.stem}_esteso.mp4")
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(clip),
         "-vf", f"tpad=stop_mode=clone:stop_duration={target - duration + 1:.2f}", "-af", "apad",
         "-t", f"{target:.2f}", "-c:v", "libx264", "-preset", "fast", "-crf", "18",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", str(extended)],
        check=True, timeout=240,
    )
    return extended, target


def process_local_video(source: Path, speaker: str, title: str, brain, media, publisher) -> Path:
    """Monta un video fornito dall'operatore. Nessun download da piattaforme esterne."""
    if not source.is_file():
        raise FileNotFoundError(f"File video non trovato: {source}")
    if source.suffix.lower() not in VIDEO_EXTENSIONS:
        raise ValueError(f"Formato non supportato ({source.suffix}): usa MP4, MOV o M4V")

    slug = re.sub(r"[^A-Za-z0-9_-]+", "-", source.stem).strip("-")[:40] or "video"
    job_dir = ROOT / "data" / "jobs" / slug
    job_dir.mkdir(parents=True, exist_ok=True)
    duration = media._probe_duration(source)
    logger.info("File dell'operatore: %s (%.1fs)", source.name, duration)

    words = media.transcribe_file(source)
    if len(words) < 5:
        raise ValueError("Parlato non riconosciuto nel video: servono almeno alcune parole udibili")

    cand = {
        "video_id": slug, "source_name": speaker, "role": "operatore", "title": title or source.stem,
        "url": "", "duration": duration, "outlier_ratio": 1.0,
    }
    plan = normalize_cut(brain.select_viral_cut(cand, words, []), duration)
    plan["speaker_tag"] = speaker

    # MediaPipeline taglia da questo file, se presente, invece di scaricare.
    shutil.copy2(source, job_dir / "fallback_full.mp4")
    primary_mp4, primary_dur = media.download_and_crop_vertical(
        "", plan["start_sec"], plan["end_sec"], job_dir / "primary_9x16.mp4"
    )
    spoken = [w["end"] for w in words if plan["start_sec"] <= w["end"] <= plan["end_sec"] + 0.25]
    speech_end = max(spoken, default=plan["end_sec"]) - max(0.0, plan["start_sec"] - 0.25)
    primary_mp4, primary_dur = make_room_for_outro(primary_mp4, primary_dur, speech_end)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    out_file = OUTPUT_DIR / f"{dt.date.today().isoformat()}_{slug}.mp4"
    media.render_remotion(plan, primary_mp4, primary_dur, words, None, 0.0, [], out_file)
    captions = plan.get("captions", {})
    write_captions(out_file, captions)
    pub_results, status_label = publish_or_hold(publisher, out_file, captions)

    import sqlite3
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO processed_videos VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (slug, speaker, "operatore", cand["title"], "", 1.0, int(plan.get("viral_score", 0)),
             status_label, out_file.name, json.dumps(captions, ensure_ascii=False),
             dt.datetime.now().isoformat(timespec="seconds")),
        )
    export_web_dashboard_json()
    logger.info("Video pronto: %s -> %s", out_file.name, pub_results or status_label)
    return out_file


def produced_videos() -> list[Path]:
    return [p for p in OUTPUT_DIR.glob("*.mp4") if p.stat().st_size > 0]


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


def main() -> int:
    CONFIG["video_engine"]["remotion_dir"] = str(ROOT / "remotion-kit")
    scout = SocialScout(DB_PATH, CONFIG)
    brain = EditorialBrain(ROOT / "src/agent/rules_5stellew.json", CONFIG)
    media = MediaPipeline(ROOT / "data/jobs", CONFIG)
    publisher = DirectFreeMultiPublisher(CONFIG)

    local_video = os.environ.get("LOCAL_VIDEO", "").strip()
    if local_video:
        process_local_video(
            Path(local_video), os.environ.get("FORCE_SPEAKER", "").strip() or "Giovanni Currò",
            os.environ.get("VIDEO_TITLE", "").strip(), brain, media, publisher,
        )
        return exit_code()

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
        return exit_code()

    process_candidates(candidates, brain, media, publisher, curro_archive, force_url)
    return exit_code()


def exit_code() -> int:
    if produced_videos():
        return 0
    logger.error("Nessun MP4 prodotto: esecuzione fallita.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
