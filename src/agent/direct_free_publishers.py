"""Modulo Distribuzione 100% Gratuito (Zero abbonamenti SaaS, Zero VPS).
Usa direttamente le API gratuite ufficiali delle piattaforme:
1. Facebook Page Reels API (gratis) -> https://www.facebook.com/5stellew
2. Instagram Graph Reels API (gratis, tramite account IG Business collegato alla pagina FB 5stellew)
3. YouTube Data API v3 Resumable Upload (gratis, quota giornaliera gratuita per 4-5 Shorts/giorno)
4. TikTok Content Posting API Diretta (gratis per developer app registrata)
5. Telegram Bot Video Delivery (gratis: invia l'MP4 finito + testi copiabili sul telefono anche per X/backup).
"""
import json
import logging
import os
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict

from src.agent.tiktok_publisher import TikTokContentPostingClient

logger = logging.getLogger("5stellew.free_pub")


class DirectFreeMultiPublisher:
    def __init__(self, config: dict):
        self.cfg = config.get("distribution", {})

    def publish_all_free(self, video_path: Path, captions: Dict) -> Dict[str, str]:
        results: Dict[str, str] = {}

        # 1. FACEBOOK REELS (Pagina 5 Stelle W - Meta Graph API gratuita)
        fb_page_id = os.environ.get("FB_PAGE_ID_5STELLEW", "").strip()
        fb_token = os.environ.get("FB_PAGE_ACCESS_TOKEN", "").strip()
        if fb_page_id and fb_token:
            try:
                vid = self.upload_facebook_reel(fb_page_id, fb_token, video_path, captions.get("facebook", ""))
                results["facebook_5stellew"] = f"OK ({vid})"
            except Exception as exc:
                results["facebook_5stellew"] = f"ERR: {exc}"

        # 2. YOUTUBE SHORTS (YouTube Data API v3 OAuth Refresh Token gratuito)
        yt_client_id = os.environ.get("YT_CLIENT_ID", "").strip()
        yt_client_secret = os.environ.get("YT_CLIENT_SECRET", "").strip()
        yt_refresh = os.environ.get("YT_REFRESH_TOKEN", "").strip()
        if yt_client_id and yt_client_secret and yt_refresh:
            try:
                yt_id = self.upload_youtube_short(
                    yt_client_id,
                    yt_client_secret,
                    yt_refresh,
                    video_path,
                    captions.get("youtube_title", "5 Stelle W #Shorts"),
                    captions.get("youtube_desc", captions.get("facebook", "")),
                )
                results["youtube_shorts"] = f"OK ({yt_id})"
            except Exception as exc:
                results["youtube_shorts"] = f"ERR: {exc}"

        # 3. INSTAGRAM REELS (Gratis via Meta Graph API se presente URL pubblico temporaneo / GitHub Release)
        ig_user_id = os.environ.get("IG_BUSINESS_USER_ID", "").strip()
        public_video_url = os.environ.get("PUBLIC_VIDEO_TEMP_URL", "").strip()
        if ig_user_id and fb_token and public_video_url:
            try:
                ig_id = self.upload_instagram_reel(
                    ig_user_id, fb_token, public_video_url, captions.get("instagram", "")
                )
                results["instagram_reels"] = f"OK ({ig_id})"
            except Exception as exc:
                results["instagram_reels"] = f"ERR: {exc}"

        # 4. TELEGRAM BOT: Invia SEMPRE il file MP4 completo + copy pronti per 1-tap share (TikTok / X / controllo)
        tg_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
        tg_chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
        if tg_token and tg_chat:
            try:
                self.send_telegram_video_package(tg_token, tg_chat, video_path, captions, results)
                results["telegram_package"] = "OK"
            except Exception as exc:
                results["telegram_package"] = f"ERR: {exc}"

        # TikTok runs last so its API or token-rotation errors cannot block Facebook or Telegram.
        tiktok_values = (
            os.environ.get("TIKTOK_CLIENT_KEY", "").strip(),
            os.environ.get("TIKTOK_CLIENT_SECRET", "").strip(),
            os.environ.get("TIKTOK_REFRESH_TOKEN", "").strip(),
        )
        if not all(tiktok_values):
            logger.info("TikTok saltato: credenziali non configurate.")
            results["tiktok"] = "SKIPPED_NOT_CONFIGURED"
        else:
            rotation_token = os.environ.get("TIKTOK_REFRESH_TOKEN_STORE_TOKEN", "").strip()
            repository = os.environ.get("GITHUB_REPOSITORY", "").strip()
            if not rotation_token or not repository:
                logger.warning(
                    "TikTok saltato: serve TIKTOK_REFRESH_TOKEN_STORE_TOKEN con permesso "
                    "Actions secrets: write per salvare la rotazione OAuth."
                )
                results["tiktok"] = "SKIPPED_REFRESH_TOKEN_STORE_NOT_CONFIGURED"
            else:
                try:
                    tiktok_client = TikTokContentPostingClient(
                        *tiktok_values,
                        secret_store_token=rotation_token,
                        repository=repository,
                    )
                    results["tiktok"] = tiktok_client.publish_video(
                        video_path,
                        captions.get("tiktok", ""),
                        mode=os.environ.get("TIKTOK_PUBLISH_MODE", "draft").strip().lower() or "draft",
                        privacy_level=os.environ.get("TIKTOK_PRIVACY_LEVEL", "SELF_ONLY").strip()
                        or "SELF_ONLY",
                    )
                except Exception as exc:
                    logger.warning(
                        "Pubblicazione TikTok non riuscita (non bloccante): %s: %s",
                        type(exc).__name__,
                        exc,
                    )
                    results["tiktok"] = f"ERR: {type(exc).__name__}: {exc}"

        return results

    def upload_facebook_reel(self, page_id: str, token: str, video_path: Path, description: str) -> str:
        base = f"https://graph.facebook.com/v21.0/{page_id}/video_reels"
        init_data = urllib.parse.urlencode({"upload_phase": "start", "access_token": token}).encode()
        with urllib.request.urlopen(urllib.request.Request(base, data=init_data, method="POST"), timeout=30) as r:
            info = json.loads(r.read().decode())

        video_id, upload_url = info["video_id"], info["upload_url"]
        raw = video_path.read_bytes()
        up_req = urllib.request.Request(
            upload_url,
            data=raw,
            headers={"Authorization": f"OAuth {token}", "offset": "0", "file_size": str(len(raw))},
            method="POST",
        )
        with urllib.request.urlopen(up_req, timeout=300):
            pass

        fin_data = urllib.parse.urlencode({
            "upload_phase": "finish",
            "video_id": video_id,
            "video_state": "PUBLISHED",
            "description": description,
            "access_token": token,
        }).encode()
        with urllib.request.urlopen(urllib.request.Request(base, data=fin_data, method="POST"), timeout=30):
            pass
        return video_id

    def upload_youtube_short(
        self, client_id: str, client_secret: str, refresh_token: str, video_path: Path, title: str, desc: str
    ) -> str:
        # Scambia refresh token per access token
        tok_data = urllib.parse.urlencode({
            "client_id": client_id,
            "client_secret": client_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        }).encode()
        with urllib.request.urlopen(
            urllib.request.Request("https://oauth2.googleapis.com/token", data=tok_data, method="POST"), timeout=20
        ) as r:
            access_token = json.loads(r.read().decode())["access_token"]

        meta = {
            "snippet": {
                "title": (title[:92] + " #Shorts") if "#Shorts" not in title else title[:100],
                "description": desc,
                "categoryId": "25",  # News & Politics
            },
            "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False},
        }
        init_req = urllib.request.Request(
            "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
            data=json.dumps(meta).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json; charset=UTF-8",
                "X-Upload-Content-Type": "video/mp4",
                "X-Upload-Content-Length": str(video_path.stat().st_size),
            },
            method="POST",
        )
        with urllib.request.urlopen(init_req, timeout=30) as resp:
            upload_location = resp.headers["Location"]

        put_req = urllib.request.Request(
            upload_location,
            data=video_path.read_bytes(),
            headers={"Authorization": f"Bearer {access_token}", "Content-Type": "video/mp4"},
            method="PUT",
        )
        with urllib.request.urlopen(put_req, timeout=300) as resp:
            out = json.loads(resp.read().decode())
        return out["id"]

    def upload_instagram_reel(self, ig_user_id: str, token: str, video_url: str, caption: str) -> str:
        base = f"https://graph.facebook.com/v21.0/{ig_user_id}"
        create_data = urllib.parse.urlencode({
            "media_type": "REELS",
            "video_url": video_url,
            "caption": caption,
            "access_token": token,
        }).encode()
        with urllib.request.urlopen(urllib.request.Request(f"{base}/media", data=create_data, method="POST"), timeout=30) as r:
            creation_id = json.loads(r.read().decode())["id"]

        for _ in range(12):
            time.sleep(8)
            st_url = f"https://graph.facebook.com/v21.0/{creation_id}?fields=status_code&access_token={token}"
            with urllib.request.urlopen(st_url, timeout=20) as r:
                code = json.loads(r.read().decode()).get("status_code")
            if code == "FINISHED":
                break

        pub_data = urllib.parse.urlencode({"creation_id": creation_id, "access_token": token}).encode()
        with urllib.request.urlopen(urllib.request.Request(f"{base}/media_publish", data=pub_data, method="POST"), timeout=30) as r:
            return json.loads(r.read().decode())["id"]

    def send_telegram_video_package(
        self, bot_token: str, chat_id: str, video_path: Path, captions: Dict, status: Dict
    ):
        boundary = "----TgFreeBoundary5SW"
        caption_summary = (
            f"⭐ 5 STELLE W — Reel Animato Pronto\n"
            f"Esito API: {json.dumps(status, ensure_ascii=False)}\n\n"
            f"📌 TIKTOK: {captions.get('tiktok', '')[:220]}\n\n"
            f"📌 X: {captions.get('x', '')[:200]}"
        )[:1000]

        parts = []
        for k, v in [("chat_id", chat_id), ("caption", caption_summary)]:
            parts.append(
                f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode("utf-8")
            )
        file_header = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="video"; filename="{video_path.name}"\r\n'
            f"Content-Type: video/mp4\r\n\r\n"
        ).encode("utf-8")
        body = b"".join(parts) + file_header + video_path.read_bytes() + f"\r\n--{boundary}--\r\n".encode("utf-8")

        req = urllib.request.Request(
            f"https://api.telegram.org/bot{bot_token}/sendVideo",
            data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=180):
            pass
