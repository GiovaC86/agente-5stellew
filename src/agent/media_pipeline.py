"""Modulo 3: Pipeline Audio/Video Autonoma (faster-whisper + Face Crop 9:16 + Remotion).
Compatibile con Deno EJS + bgutil PO-Token + Cookie fallback su GitHub Actions.
"""
import json
import logging
import shutil
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2

logger = logging.getLogger("5stellew.media")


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

    def _js_runtime_args(self) -> List[str]:
        """Rileva il percorso assoluto di deno o node per evitare che yt-dlp non li trovi nel PATH."""
        runtimes = []
        deno_bin = shutil.which("deno")
        node_bin = shutil.which("node")
        if deno_bin:
            runtimes.append(f"deno:{deno_bin}")
        if node_bin:
            runtimes.append(f"node:{node_bin}")
        if not runtimes:
            return []
        return ["--js-runtimes", ",".join(runtimes)]

    def _run_yt_dlp_resilient(self, base_args: List[str], url: str, timeout: int = 240) -> None:
        """Esegue yt-dlp combinando Deno EJS + PO-Token (bgutil) + Cookie fallback."""
        cookies_path = Path("/tmp/cookies.txt")
        has_cookies = cookies_path.exists() and cookies_path.stat().st_size > 0
        js_args = self._js_runtime_args()
        pot_arg = "youtubepot-bgutilhttp:base_url=http://127.0.0.1:4416"

        # Ordine ottimale:
        # 1) Senza cookie + PO-Token bgutil + client mweb/web (evita blocco SABR-only legato all'account!)
        # 2) Con cookie + PO-Token bgutil + web_creator / tv / web_safari
        # 3) Con cookie + default client + Deno EJS
        # 4) Senza cookie + android_vr
        strategies: List[Tuple[str, List[str]]] = [
            (
                "pot+nocookies+mweb,web",
                [
                    "--extractor-args", f"youtube:player_client=mweb,web;{pot_arg}",
                ],
            ),
            (
                "pot+nocookies+web_safari,ios",
                [
                    "--extractor-args", f"youtube:player_client=web_safari,ios;{pot_arg}",
                ],
            ),
        ]

        if has_cookies:
            strategies.append((
                "pot+cookies+web_creator,web_safari",
                [
                    "--cookies", str(cookies_path),
                    "--extractor-args", f"youtube:player_client=web_creator,web_safari,tv;{pot_arg}",
                ],
            ))
            strategies.append((
                "pot+cookies+default",
                [
                    "--cookies", str(cookies_path),
                    "--extractor-args", pot_arg,
                ],
            ))

        strategies.append((
            "nocookies+android_vr",
            [
                "--extractor-args", "youtube:player_client=android_vr",
            ],
        ))

        last_err: Optional[Exception] = None
        for label, extra_args in strategies:
            cmd = [
                "yt-dlp",
                "--no-playlist",
                "--remote-components", "ejs:github",
                *js_args,
                *extra_args,
                *base_args,
                url,
            ]
            try:
                logger.info("Avvio yt-dlp strategia=%s...", label)
                subprocess.run(cmd, check=True, timeout=timeout)
                logger.info("Download riuscito con strategia=%s!", label)
                return
            except subprocess.CalledProcessError as exc:
                logger.warning("yt-dlp fallito con strategia=%s (exit %s), provo fallback...", label, exc.returncode)
                last_err = exc

        if last_err is not None:
            raise last_err

    def download_audio_and_transcribe(self, url: str, job_dir: Path) -> List[Dict]:
        """Scarica la traccia audio (o video leggero se audio separato assente) e trascrive."""
        job_dir.mkdir(parents=True, exist_ok=True)
        for old in job_dir.glob("full_audio.*"):
            old.unlink(missing_ok=True)

        out_tpl = str(job_dir / "full_audio.%(ext)s")
        self._run_yt_dlp_resilient(
            [
                "-f", "ba[ext=m4a]/ba/b[height<=480]/b",
                "-o", out_tpl,
            ],
            url,
            timeout=240,
        )

        matches = [p for p in job_dir.glob("full_audio.*") if p.suffix not in (".part", ".ytdl")]
        if not matches:
            raise FileNotFoundError(f"Nessun file audio scaricato in {job_dir}")
        return self.transcribe_file(matches[0])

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
        """Scarica solo il segmento [start_sec, end_sec], centra il volto in 9:16 e normalizza a -14 LUFS."""
        raw_clip = out_mp4.parent / f"raw_{out_mp4.stem}.mp4"
        raw_clip.unlink(missing_ok=True)
        section_arg = f"*{max(0.0, start_sec - 0.25):.2f}-{end_sec + 0.25:.2f}"
        self._run_yt_dlp_resilient(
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
            "src/index.ts",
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
