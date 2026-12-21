"""Modulo 3: Pipeline Audio/Video Autonoma (faster-whisper + Face Crop 9:16 + Remotion).
Include:
- yt-dlp GitHub Master + Deno singolo pulito + bgutil PO-Token
- Fallback API Mirror (Piped / Invidious) + Fallback Browser Chromium reale (Playwright)
"""
import json
import logging
import re
import shutil
import subprocess
import urllib.request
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
        """Passa UN SOLO runtime JS con sintassi pulita (senza virgole!). Deno e' abilitato di default in yt-dlp."""
        deno_bin = shutil.which("deno")
        if deno_bin:
            return ["--js-runtimes", f"deno:{deno_bin}"]
        node_bin = shutil.which("node")
        if node_bin:
            return ["--js-runtimes", f"node:{node_bin}"]
        return []

    def _extract_video_id(self, url: str) -> str:
        m = re.search(r"(?:v=|/shorts/|youtu\.be/)([\w-]{11})", url)
        return m.group(1) if m else ""

    def _run_yt_dlp_resilient(self, base_args: List[str], url: str, timeout: int = 240) -> bool:
        """Tenta yt-dlp con Deno pulito + bgutil PO-Token + player_js_variant compatibile."""
        cookies_path = Path("/tmp/cookies.txt")
        has_cookies = cookies_path.exists() and cookies_path.stat().st_size > 0
        js_args = self._js_runtime_args()
        pot_arg = "youtubepot-bgutilhttp:base_url=http://127.0.0.1:4416"

        strategies: List[Tuple[str, List[str]]] = []
        if has_cookies:
            strategies.append((
                "cookies+default+deno",
                [
                    "--cookies", str(cookies_path),
                    "--extractor-args", f"youtube:{pot_arg}",
                ],
            ))
            strategies.append((
                "cookies+web_safari+main_js",
                [
                    "--cookies", str(cookies_path),
                    "--extractor-args", f"youtube:player_client=web_safari,web;player_js_variant=main;{pot_arg}",
                ],
            ))
            strategies.append((
                "cookies+mweb+hls",
                [
                    "--cookies", str(cookies_path),
                    "--extractor-args", f"youtube:player_client=mweb,tv;formats=missing_pot;{pot_arg}",
                ],
            ))

        strategies.append((
            "nocookies+pot+default",
            [
                "--extractor-args", f"youtube:formats=missing_pot;{pot_arg}",
            ],
        ))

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
                logger.info("Download yt-dlp riuscito con strategia=%s!", label)
                return True
            except subprocess.CalledProcessError as exc:
                logger.warning("yt-dlp fallito con strategia=%s (exit %s)...", label, exc.returncode)

        return False

    def _download_via_invidious_or_piped(self, url: str, dest_mp4: Path) -> bool:
        """Fallback 2: scarica lo stream MP4 progressivo tramite API pubbliche Piped/Invidious."""
        vid = self._extract_video_id(url)
        if not vid:
            return False

        piped_apis = [
            f"https://pipedapi.kavin.rocks/streams/{vid}",
            f"https://pipedapi.adminforge.de/streams/{vid}",
            f"https://api.piped.private.coffee/streams/{vid}",
        ]
        headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Chrome/126.0.0.0 Safari/537.36"}

        for api_url in piped_apis:
            try:
                logger.info("Provo fallback Piped API: %s", api_url)
                req = urllib.request.Request(api_url, headers=headers)
                with urllib.request.urlopen(req, timeout=15) as resp:
                    data = json.loads(resp.read().decode("utf-8", errors="ignore"))
                hls_url = data.get("hls")
                if hls_url:
                    subprocess.run(
                        [
                            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                            "-i", hls_url, "-c", "copy", str(dest_mp4),
                        ],
                        check=True,
                        timeout=240,
                    )
                    if dest_mp4.exists() and dest_mp4.stat().st_size > 50_000:
                        logger.info("Download riuscito tramite Piped HLS!")
                        return True

                v_streams = [s for s in data.get("videoStreams", []) if not s.get("videoOnly") and s.get("url")]
                if v_streams:
                    stream_url = v_streams[0]["url"]
                    subprocess.run(
                        [
                            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                            "-i", stream_url, "-c", "copy", str(dest_mp4),
                        ],
                        check=True,
                        timeout=240,
                    )
                    if dest_mp4.exists() and dest_mp4.stat().st_size > 50_000:
                        logger.info("Download riuscito tramite Piped progressive MP4!")
                        return True
            except Exception as exc:
                logger.warning("Piped API %s non disponibile: %s", api_url, exc)

        invidious_apis = [
            f"https://inv.nadeko.net/api/v1/videos/{vid}",
            f"https://invidious.nerdvpn.de/api/v1/videos/{vid}",
            f"https://yewtu.be/api/v1/videos/{vid}",
        ]
        for api_url in invidious_apis:
            try:
                logger.info("Provo fallback Invidious API: %s", api_url)
                req = urllib.request.Request(api_url, headers=headers)
                with urllib.request.urlopen(req, timeout=15) as resp:
                    data = json.loads(resp.read().decode("utf-8", errors="ignore"))
                fmt_streams = data.get("formatStreams", [])
                if fmt_streams and fmt_streams[0].get("url"):
                    stream_url = fmt_streams[-1]["url"]
                    subprocess.run(
                        [
                            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                            "-i", stream_url, "-c", "copy", str(dest_mp4),
                        ],
                        check=True,
                        timeout=240,
                    )
                    if dest_mp4.exists() and dest_mp4.stat().st_size > 50_000:
                        logger.info("Download riuscito tramite Invidious MP4!")
                        return True
            except Exception as exc:
                logger.warning("Invidious API %s non disponibile: %s", api_url, exc)

        return False

    def _load_netscape_cookies_for_playwright(self, cookies_file: Path) -> List[Dict]:
        cookies = []
        if not cookies_file.exists():
            return cookies
        for line in cookies_file.read_text(encoding="utf-8", errors="ignore").splitlines():
            if not line or line.startswith("#"):
                continue
            parts = line.split("\t")
            if len(parts) >= 7:
                domain, _, path, secure, expires, name, value = parts[:7]
                item = {
                    "name": name,
                    "value": value,
                    "domain": domain,
                    "path": path,
                    "secure": secure.upper() == "TRUE",
                }
                try:
                    exp_int = int(expires)
                    if exp_int > 0:
                        item["expires"] = exp_int
                except ValueError:
                    pass
                cookies.append(item)
        return cookies

    def _download_via_playwright_chromium(self, url: str, dest_mp4: Path) -> bool:
        """Fallback 3: apre YouTube con un vero Chromium headless + cookie ed estrae gli URL firmati dal browser."""
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            logger.warning("Playwright non installato, salto fallback browser.")
            return False

        logger.info("Avvio fallback Chromium reale (Playwright) su %s...", url)
        captured_video: List[str] = []
        captured_audio: List[str] = []

        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(
                    headless=True,
                    args=["--autoplay-policy=no-user-gesture-required", "--mute-audio"],
                )
                context = browser.new_context(
                    user_agent=(
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
                    ),
                    locale="it-IT",
                )
                pw_cookies = self._load_netscape_cookies_for_playwright(Path("/tmp/cookies.txt"))
                if pw_cookies:
                    context.add_cookies(pw_cookies)

                page = context.new_page()

                def on_request(req):
                    u = req.url
                    if "googlevideo.com/videoplayback" in u:
                        clean_u = re.sub(r"&range=[^&]+", "", u)
                        clean_u = re.sub(r"&rn=[^&]+", "", clean_u)
                        clean_u = re.sub(r"&rbuf=[^&]+", "", clean_u)
                        if "mime=audio" in clean_u or "mime=audio%2F" in clean_u:
                            if clean_u not in captured_audio:
                                captured_audio.append(clean_u)
                        elif "mime=video" in clean_u or "mime=video%2F" in clean_u:
                            if clean_u not in captured_video:
                                captured_video.append(clean_u)

                page.on("request", on_request)
                page.goto(url, wait_until="domcontentloaded", timeout=45000)
                page.wait_for_timeout(5000)

                # Prova anche a leggere streamingData direttamente dal player JS risolto nel browser
                direct_muxed = page.evaluate(
                    """() => {
                        const pr = window.ytInitialPlayerResponse;
                        const fmts = (pr && pr.streamingData && pr.streamingData.formats) || [];
                        for (const f of fmts) {
                            if (f.url) return f.url;
                        }
                        return null;
                    }"""
                )
                ua = page.evaluate("() => navigator.userAgent")
                browser.close()

            ff_headers = f"User-Agent: {ua}\r\nReferer: https://www.youtube.com/\r\nOrigin: https://www.youtube.com\r\n"

            if direct_muxed:
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                        "-headers", ff_headers, "-i", direct_muxed,
                        "-c", "copy", str(dest_mp4),
                    ],
                    check=True,
                    timeout=240,
                )
                if dest_mp4.exists() and dest_mp4.stat().st_size > 50_000:
                    logger.info("Download riuscito tramite Playwright direct muxed URL!")
                    return True

            if captured_video and captured_audio:
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                        "-headers", ff_headers, "-i", captured_video[0],
                        "-headers", ff_headers, "-i", captured_audio[0],
                        "-c:v", "copy", "-c:a", "aac", str(dest_mp4),
                    ],
                    check=True,
                    timeout=240,
                )
                if dest_mp4.exists() and dest_mp4.stat().st_size > 50_000:
                    logger.info("Download riuscito tramite Playwright stream intercept!")
                    return True
        except Exception as exc:
            logger.warning("Fallback Playwright fallito: %s", exc)

        return False

    def _ensure_full_video_fallback(self, url: str, job_dir: Path) -> Path:
        """Scarica una sola volta l'MP4 completo tramite Piped/Invidious o Playwright e lo riusa per audio + taglio."""
        cached_mp4 = job_dir / "fallback_full.mp4"
        if cached_mp4.exists() and cached_mp4.stat().st_size > 50_000:
            return cached_mp4

        if self._download_via_invidious_or_piped(url, cached_mp4):
            return cached_mp4

        if self._download_via_playwright_chromium(url, cached_mp4):
            return cached_mp4

        raise RuntimeError(f"Tutti i metodi di download (yt-dlp, Piped, Invidious, Playwright) sono falliti per {url}")

    def download_audio_and_transcribe(self, url: str, job_dir: Path) -> List[Dict]:
        """Scarica la traccia audio (con yt-dlp o con i fallback) e trascrive parola-per-parola."""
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

        logger.warning("yt-dlp non ha scaricato l'audio: attivo i motori di backup (Piped/Invidious/Playwright)...")
        fallback_mp4 = self._ensure_full_video_fallback(url, job_dir)
        return self.transcribe_file(fallback_mp4)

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
