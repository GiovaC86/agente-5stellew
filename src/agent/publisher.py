"""Modulo 4: Distribuzione Multi-Social & Notifiche Web/Telegram.
- Pubblica direttamente sulla pagina Facebook https://www.facebook.com/5stellew via Meta Graph Reels API
  OPPURE smista in un colpo solo su Facebook, Instagram, TikTok, YouTube Shorts e X tramite Postiz API (self-hosted).
- Invia notifica istantanea con anteprima video su Telegram.
"""
import json
import logging
import os
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict

logger = logging.getLogger("5stellew.publisher")


class MultiSocialPublisher:
    def __init__(self, config: dict):
        self.dist_cfg = config.get("distribution", {})

    def publish_everywhere(self, video_path: Path, captions: Dict) -> Dict[str, str]:
        results = {}

        # 1. Pubblicazione diretta opzionale su Pagina Facebook 5 Stelle W (Meta Graph API Reels)
        fb_page_id = os.environ.get("FB_PAGE_ID_5STELLEW", "")
        fb_token = os.environ.get("FB_PAGE_ACCESS_TOKEN", "")
        if fb_page_id and fb_token and not self.dist_cfg.get("use_postiz", True):
            try:
                reel_id = self._publish_facebook_reel_direct(
                    fb_page_id, fb_token, video_path, captions.get("facebook", "")
                )
                results["facebook_direct"] = f"OK (reel_id={reel_id})"
            except Exception as exc:
                results["facebook_direct"] = f"ERRORE: {exc}"

        # 2. Smistamento unificato Multi-Social tramite Postiz self-hosted (FB + IG + TikTok + YT Shorts + X)
        postiz_key = os.environ.get("POSTIZ_API_KEY", "")
        if self.dist_cfg.get("use_postiz", True) and postiz_key:
            try:
                post_id = self._publish_via_postiz(postiz_key, video_path, captions)
                results["postiz_multisocial"] = f"OK (bundle={post_id})"
            except Exception as exc:
                results["postiz_multisocial"] = f"ERRORE: {exc}"

        # 3. Notifica Telegram sul telefono
        if self.dist_cfg.get("telegram_notifications", True):
            self.notify_telegram(video_path, captions, results)

        return results

    def _publish_facebook_reel_direct(
        self, page_id: str, token: str, video_path: Path, description: str
    ) -> str:
        """Flusso ufficiale Meta Graph API v21.0 per caricamento Reels su Pagina Facebook."""
        base = f"https://graph.facebook.com/v21.0/{page_id}/video_reels"
        # Step 1: Start session
        init_data = urllib.parse.urlencode({
            "upload_phase": "start",
            "access_token": token,
        }).encode("utf-8")
        req = urllib.request.Request(base, data=init_data, method="POST")
        with urllib.request.urlopen(req, timeout=30) as resp:
            start_info = json.loads(resp.read().decode("utf-8"))

        video_id = start_info["video_id"]
        upload_url = start_info["upload_url"]

        # Step 2: Binary upload
        raw_bytes = video_path.read_bytes()
        up_req = urllib.request.Request(
            upload_url,
            data=raw_bytes,
            headers={
                "Authorization": f"OAuth {token}",
                "offset": "0",
                "file_size": str(len(raw_bytes)),
            },
            method="POST",
        )
        with urllib.request.urlopen(up_req, timeout=300):
            pass

        # Step 3: Finish & Publish
        fin_data = urllib.parse.urlencode({
            "upload_phase": "finish",
            "video_id": video_id,
            "video_state": "PUBLISHED",
            "description": description,
            "access_token": token,
        }).encode("utf-8")
        fin_req = urllib.request.Request(base, data=fin_data, method="POST")
        with urllib.request.urlopen(fin_req, timeout=30):
            pass
        return video_id

    def _publish_via_postiz(self, api_key: str, video_path: Path, captions: Dict) -> str:
        """Invia il video renderizzato e le caption personalizzate per ogni piattaforma a Postiz."""
        api_url = self.dist_cfg.get("postiz_api_url", "http://postiz:3000/api/public/v1").rstrip("/")
        # Upload media
        boundary = "----5StelleWBoundary987654"
        file_bytes = video_path.read_bytes()
        body = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="{video_path.name}"\r\n'
            f"Content-Type: video/mp4\r\n\r\n"
        ).encode("utf-8") + file_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")

        up_req = urllib.request.Request(
            f"{api_url}/upload",
            data=body,
            headers={
                "Authorization": api_key,
                "Content-Type": f"multipart/form-data; boundary={boundary}",
            },
            method="POST",
        )
        with urllib.request.urlopen(up_req, timeout=180) as resp:
            media_info = json.loads(resp.read().decode("utf-8"))

        media_id = media_info.get("id") or media_info.get("path")
        channels_map = json.loads(os.environ.get("POSTIZ_CHANNEL_IDS_JSON", "{}"))
        posts_payload = []
        for platform, ch_id in channels_map.items():
            copy_txt = captions.get(platform) or captions.get("facebook", "")
            posts_payload.append({
                "integration": {"id": ch_id},
                "value": [{"content": copy_txt, "image": [{"id": media_id, "path": media_id}]}],
            })

        post_req = urllib.request.Request(
            f"{api_url}/posts",
            data=json.dumps({"type": "now", "posts": posts_payload}).encode("utf-8"),
            headers={"Authorization": api_key, "Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(post_req, timeout=60) as resp:
            out = json.loads(resp.read().decode("utf-8"))
        return str(out.get("id", "scheduled"))

    def notify_telegram(self, video_path: Path, captions: Dict, status: Dict[str, str]):
        bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
        chat_id = os.environ.get("TELEGRAM_CHAT_ID", "")
        if not bot_token or not chat_id:
            return
        msg = (
            f"⭐ *5 Stelle W — Nuovo Reel Pronto*\n"
            f"File: `{video_path.name}`\n"
            f"Stato invio: `{json.dumps(status, ensure_ascii=False)}`\n\n"
            f"*Copy Facebook:*\n{captions.get('facebook', '')[:400]}"
        )
        data = urllib.parse.urlencode({
            "chat_id": chat_id,
            "text": msg,
            "parse_mode": "Markdown",
        }).encode("utf-8")
        try:
            urllib.request.urlopen(
                f"https://api.telegram.org/bot{bot_token}/sendMessage", data=data, timeout=15
            )
        except Exception as exc:
            logger.warning("Notifica Telegram non riuscita: %s", exc)
