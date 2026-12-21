"""Pipeline audio/video with standard yt-dlp, transcription, vertical crop, and Remotion."""
import json
import logging
import shutil
import subprocess
from pathlib import Path
from typing import Dict, List, Tuple

import cv2

logger = logging.getLogger("5stellew.media")
YOUTUBE_COOKIES_PATH = Path("/tmp/cookies.txt")


class MediaDownloadError(RuntimeError):
    """Raised when a source cannot be downloaded with the standard yt-dlp client."""


class MediaPipeline:
    def __init__(self, work_root: Path, config: dict):
        self.work_root = work_root
        self.cfg = config.get("video_engine", {})
        self.remotion_dir = Path(self.cfg.get("remotion_dir", "remotion-kit"))
        self._whisper = None

    def _get_whisper(self):
        if self._whisper is None:
            from faster_whisper import WhisperModel
            model_name = self.cfg.get("whisper_model", "small")
            self._whisper = WhisperModel(model_name, device="cpu", compute_type="int8")
        return self._whisper

    def _run_yt_dlp_resilient(self, base_args: List[str], url: str, timeout: int = 240) -> bool:
        """Retry yt-dlp with the configured Netscape cookies on every attempt."""
        cookie_args = []
        if YOUTUBE_COOKIES_PATH.is_file() and YOUTUBE_COOKIES_PATH.stat().st_size > 0:
            cookie_args = ["--cookies", str(YOUTUBE_COOKIES_PATH)]

        for attempt in range(1, 3):
            cmd = [
                "yt-dlp",
                "--no-playlist",
                *cookie_args,
                *base_args,
                url,
            ]
            try:
                logger.info("Avvio yt-dlp standard (tentativo %s/2)...", attempt)
                subprocess.run(cmd, check=True, timeout=timeout)
                logger.info("Download yt-dlp standard riuscito.")
                return True
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired, FileNotFoundError) as exc:
                logger.warning("yt-dlp standard fallito al tentativo %s/2: %s", attempt, exc)

        return False

    def _ensure_full_video_fallback(self, url: str, job_dir: Path) -> Path:
        """Download a full local copy with yt-dlp for section-cropping fallback."""
        cached_mp4 = job_dir / "fallback_full.mp4"
        if cached_mp4.exists() and cached_mp4.stat().st_size > 50_000:
            return cached_mp4

        ok = self._run_yt_dlp_resilient(
            [
                "-f", "bv*[height<=1080]+ba/b[height<=1080]/bv*+ba/b",
                "--merge-output-format", "mp4",
                "-o", str(cached_mp4),
            ],
            url,
            timeout=300,
        )
        if ok and cached_mp4.exists() and cached_mp4.stat().st_size > 50_000:
            return cached_mp4

        raise MediaDownloadError(f"yt-dlp standard non ha scaricato il video completo: {url}")

    def download_audio_and_transcribe(self, url: str, job_dir: Path) -> List[Dict]:
        """Scarica la traccia audio con yt-dlp standard e trascrive parola per parola."""
        job_dir.mkdir(parents=True, exist_ok=True)
        for old in job_dir.glob("full_audio.*"):
            old.unlink(missing_ok=True)

        out_tpl = str(job_dir / "full_audio.%(ext)s")
        ok = self._run_yt_dlp_resilient(
            [
                "-f", "ba[ext=m4a]/ba/b[height<=480]/b",
                "-o", out_tpl,
            ],
            url,
            timeout=240,
        )

        if ok:
            matches = [p for p in job_dir.glob("full_audio.*") if p.suffix not in (".part", ".ytdl")]
            if matches:
                return self.transcribe_file(matches[0])

        raise MediaDownloadError(f"yt-dlp standard non ha scaricato l'audio: {url}")

    def transcribe_file(self, media_path: Path) -> List[Dict]:
        model = self._get_whisper()
        segments, _ = model.transcribe(
            str(media_path),
            language=self.cfg.get("whisper_language", "it"),
            word_timestamps=True,
            vad_filter=True,
        )
        words = []
        for seg in segments:
            for w in (seg.words or []):
                words.append({
                    "text": w.word.strip(),
                    "start": round(float(w.start), 3),
                    "end": round(float(w.end), 3),
                })
        return words

    def download_and_crop_vertical(
        self, url: str, start_sec: float, end_sec: float, out_mp4: Path
    ) -> Tuple[Path, float]:
        """Scarica solo il segmento [start_sec, end_sec] (o taglia dal fallback locale), centra il volto in 9:16."""
        raw_clip = out_mp4.parent / f"raw_{out_mp4.stem}.mp4"
        raw_clip.unlink(missing_ok=True)
        t_start = max(0.0, start_sec - 0.25)
        t_end = end_sec + 0.25

        cached_fallback = out_mp4.parent / "fallback_full.mp4"
        if cached_fallback.exists() and cached_fallback.stat().st_size > 50_000:
            subprocess.run(
                [
                    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-ss", f"{t_start:.2f}", "-to", f"{t_end:.2f}",
                    "-i", str(cached_fallback),
                    "-c:v", "libx264", "-preset", "fast", "-crf", "18",
                    "-c:a", "aac", str(raw_clip),
                ],
                check=True,
                timeout=180,
            )
        else:
            section_arg = f"*{t_start:.2f}-{t_end:.2f}"
            ok = self._run_yt_dlp_resilient(
                [
                    "-f", "bv*[height<=1080]+ba/b[height<=1080]/bv*+ba/b",
                    "--download-sections", section_arg,
                    "--force-keyframes-at-cuts",
                    "--merge-output-format", "mp4",
                    "-o", str(raw_clip),
                ],
                url,
                timeout=300,
            )
            if not ok or not raw_clip.exists():
                full_mp4 = self._ensure_full_video_fallback(url, out_mp4.parent)
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                        "-ss", f"{t_start:.2f}", "-to", f"{t_end:.2f}",
                        "-i", str(full_mp4),
                        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
                        "-c:a", "aac", str(raw_clip),
                    ],
                    check=True,
                    timeout=180,
                )

        face_x_ratio = self._detect_speaker_x_center(raw_clip)
        self._convert_to_vertical_lufs(raw_clip, out_mp4, face_x_ratio)
        dur = self._probe_duration(out_mp4)
        return out_mp4, dur

    def _detect_speaker_x_center(self, video_path: Path) -> float:
        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            return 0.5
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 1)
        cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        )
        centers = []
        for idx in range(1, 13):
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(total_frames * idx / 13))
            ok, frame = cap.read()
            if not ok or frame is None:
                continue
            h, w = frame.shape[:2]
            if h > w:
                cap.release()
                return 0.5
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = cascade.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=5, minSize=(48, 48))
            if len(faces) > 0:
                fx, fy, fw, fh = max(faces, key=lambda b: b[2] * b[3])
                centers.append((fx + fw / 2.0) / w)
        cap.release()
        if not centers:
            return 0.5
        centers.sort()
        return float(centers[len(centers) // 2])

    def _convert_to_vertical_lufs(self, src: Path, dst: Path, x_ratio: float):
        lufs = self.cfg.get("target_lufs", -14.0)
        tp = self.cfg.get("true_peak", -1.0)
        vf = (
            f"scale=-2:1920,"
            f"crop=1080:1920:'clip(iw*{x_ratio:.3f}-540,0,iw-1080)':0,"
            f"fps=30,setsar=1"
        )
        af = f"loudnorm=I={lufs}:TP={tp}:LRA=11"
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(src),
            "-vf", vf,
            "-af", af,
            "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k",
            str(dst),
        ]
        subprocess.run(cmd, check=True, timeout=240)

    def _probe_duration(self, path: Path) -> float:
        cmd = [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(path),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        return round(float(res.stdout.strip()), 2)

    def render_remotion(
        self,
        plan: Dict,
        primary_clip: Path,
        primary_dur: float,
        all_words: List[Dict],
        curro_clip: Path | None,
        curro_dur: float,
        curro_words: List[Dict],
        output_mp4: Path,
    ) -> Path:
        pub_dir = self.remotion_dir / "public" / "jobs"
        pub_dir.mkdir(parents=True, exist_ok=True)

        p_name = f"primary_{output_mp4.stem}.mp4"
        shutil.copy2(primary_clip, pub_dir / p_name)

        kw_set = {k.lower() for k in plan.get("keywords_to_highlight", [])}
        t0 = float(plan["start_sec"])
        t1 = float(plan["end_sec"])
        rel_words = []
        for w in all_words:
            if w["end"] >= t0 and w["start"] <= t1:
                clean_w = w["text"].strip('.,;:!?"\'«»()').lower()
                rel_words.append({
                    "text": w["text"],
                    "start": round(max(0.0, w["start"] - t0), 3),
                    "end": round(min(primary_dur, w["end"] - t0), 3),
                    "key": clean_w in kw_set or any(ch.isdigit() for ch in clean_w),
                })

        is_combo = plan.get("mode") == "combo" and curro_clip is not None and curro_clip.exists()
        comp_id = (
            self.cfg.get("composition_combo", "FiveStarsWCombo")
            if is_combo
            else self.cfg.get("composition_single", "FiveStarsWSingle")
        )

        props = {
            "primaryVideo": f"jobs/{p_name}",
            "primaryDuration": primary_dur,
            "speakerTag": plan.get("speaker_tag", "MoVimento 5 Stelle"),
            "brandHeader": "5 STELLE W",
            "outroCta": "SEGUI LA PAGINA",
            "outroHandle": "@5stellew",
            "banner": plan.get("banner"),
            "words": rel_words,
            "callouts": [
                {
                    "at": c.get("at_relative_sec", 6.0),
                    "dur": c.get("dur", 3.2),
                    "props": {
                        "prefix": c.get("prefix", ""),
                        "text": c.get("text", ""),
                        "suffix": c.get("suffix", ""),
                        "label": c.get("label", ""),
                        "source": c.get("source", ""),
                    },
                }
                for c in plan.get("callouts", [])
            ],
        }

        if is_combo and curro_clip:
            c_name = f"curro_{output_mp4.stem}.mp4"
            shutil.copy2(curro_clip, pub_dir / c_name)
            props["curroVideo"] = f"jobs/{c_name}"
            props["curroDuration"] = curro_dur
            props["curroWords"] = curro_words
            props["curroRoleTag"] = "L'analisi dei conti — Giovanni Currò"

        props_file = output_mp4.parent / "props.json"
        props_file.write_text(json.dumps(props, ensure_ascii=False, indent=2), encoding="utf-8")

        output_mp4.parent.mkdir(parents=True, exist_ok=True)
        cmd = [
            "npx", "remotion", "render",
            "src/index.tsx",
            comp_id,
            str(output_mp4.resolve()),
            f"--props={props_file.resolve()}",
            "--codec=h264",
            "--log=error",
        ]
        subprocess.run(cmd, cwd=str(self.remotion_dir), check=True, timeout=600)

        (pub_dir / p_name).unlink(missing_ok=True)
        if is_combo:
            (pub_dir / f"curro_{output_mp4.stem}.mp4").unlink(missing_ok=True)

        return output_mp4
