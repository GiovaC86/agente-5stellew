"""TikTok Content Posting API client for generated MP4s."""

import json
import os
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit


class TikTokPublishError(RuntimeError):
    """Raised when a TikTok upload or required token rotation fails."""


class TikTokContentPostingClient:
    TOKEN_URL = "https://open.tiktokapis.com/v2/oauth/token/"
    DRAFT_INIT_URL = "https://open.tiktokapis.com/v2/post/publish/inbox/video/init/"
    DIRECT_INIT_URL = "https://open.tiktokapis.com/v2/post/publish/video/init/"
    CREATOR_INFO_URL = "https://open.tiktokapis.com/v2/post/publish/creator_info/query/"
    STATUS_URL = "https://open.tiktokapis.com/v2/post/publish/status/fetch/"
    DEFAULT_CHUNK_SIZE = 10_000_000
    MIN_CHUNK_SIZE = 5_000_000
    MAX_CHUNK_SIZE = 64_000_000
    MAX_CHUNKS = 1000
    STATUS_ATTEMPTS = 10
    STATUS_WAIT_SEC = 6

    def __init__(
        self,
        client_key: str,
        client_secret: str,
        refresh_token: str,
        secret_store_token: str,
        repository: str,
    ):
        self.client_key = client_key
        self.client_secret = client_secret
        self.refresh_token = refresh_token
        self.secret_store_token = secret_store_token
        self.repository = repository

    def publish_video(
        self,
        video_path: Path,
        caption: str,
        mode: str = "draft",
        privacy_level: str = "SELF_ONLY",
    ) -> str:
        if mode not in ("draft", "publish"):
            raise TikTokPublishError("TIKTOK_PUBLISH_MODE deve essere draft oppure publish")
        if not video_path.is_file() or video_path.suffix.lower() != ".mp4":
            raise TikTokPublishError("Il file TikTok deve essere un MP4 esistente")

        video_size = video_path.stat().st_size
        if video_size <= 0:
            raise TikTokPublishError("Il file MP4 TikTok è vuoto")
        chunk_size = min(self.DEFAULT_CHUNK_SIZE, video_size)
        # TikTok arrotonda per difetto: i byte residui finiscono nell'ultimo chunk.
        chunk_count = video_size // chunk_size
        if chunk_count == 1:
            chunk_size = video_size
        if not 1 <= chunk_count <= self.MAX_CHUNKS:
            raise TikTokPublishError("Il piano TikTok deve contenere da 1 a 1.000 chunk")

        access_token = self._refresh_access_token()
        if mode == "publish":
            self._validate_privacy_level(access_token, privacy_level)
            init_url = self.DIRECT_INIT_URL
            init_payload = {
                "post_info": {
                    "title": self._truncate_caption(caption),
                    "privacy_level": privacy_level,
                    "brand_content_toggle": False,
                    "brand_organic_toggle": False,
                },
                "source_info": {
                    "source": "FILE_UPLOAD",
                    "video_size": video_size,
                    "chunk_size": chunk_size,
                    "total_chunk_count": chunk_count,
                },
            }
        else:
            init_url = self.DRAFT_INIT_URL
            init_payload = {
                "source_info": {
                    "source": "FILE_UPLOAD",
                    "video_size": video_size,
                    "chunk_size": chunk_size,
                    "total_chunk_count": chunk_count,
                }
            }

        init_result = self._post_json(
            init_url, init_payload, access_token, "inizializzazione upload"
        )
        data = init_result.get("data", {})
        publish_id = data.get("publish_id")
        upload_url = data.get("upload_url")
        if not isinstance(publish_id, str) or not publish_id:
            raise TikTokPublishError("TikTok non ha restituito un publish_id")
        if not isinstance(upload_url, str) or not self._is_tiktok_upload_url(upload_url):
            raise TikTokPublishError("TikTok non ha restituito un upload_url HTTPS valido")

        self._upload_chunks(video_path, upload_url, video_size, chunk_size, chunk_count)
        for attempt in range(self.STATUS_ATTEMPTS):
            if attempt:
                time.sleep(self.STATUS_WAIT_SEC)
            status_data = self._post_json(
                self.STATUS_URL, {"publish_id": publish_id}, access_token, "verifica stato"
            ).get("data", {})
            status = status_data.get("status", "UNKNOWN")
            if status in ("FAILED", "SEND_TO_USER_INBOX", "PUBLISH_COMPLETE"):
                break
        if status == "FAILED":
            fail_reason = status_data.get("fail_reason", "unknown")
            raise TikTokPublishError(f"Elaborazione TikTok fallita ({fail_reason})")
        if mode == "draft":
            return "DRAFT_SENT_TO_INBOX" if status == "SEND_TO_USER_INBOX" else "DRAFT_PROCESSING"
        return "OK_PUBLISHED" if status == "PUBLISH_COMPLETE" else "PUBLISH_PENDING"

    def _refresh_access_token(self) -> str:
        result = self._post_form(
            self.TOKEN_URL,
            {
                "client_key": self.client_key,
                "client_secret": self.client_secret,
                "grant_type": "refresh_token",
                "refresh_token": self.refresh_token,
            },
            "aggiornamento token",
        )
        access_token = result.get("access_token")
        rotated_refresh_token = result.get("refresh_token")
        if not isinstance(access_token, str) or not access_token:
            raise TikTokPublishError("TikTok non ha restituito un access token")
        if not isinstance(rotated_refresh_token, str) or not rotated_refresh_token:
            raise TikTokPublishError("TikTok non ha restituito il refresh token ruotato")
        if rotated_refresh_token != self.refresh_token:
            self._persist_rotated_refresh_token(rotated_refresh_token)
        return access_token

    def _persist_rotated_refresh_token(self, refresh_token: str) -> None:
        if not self.secret_store_token or not self.repository:
            raise TikTokPublishError(
                "Refresh token TikTok ruotato: configura un token GitHub con permesso "
                "Actions secrets: write per salvarlo in modo sicuro"
            )
        env = os.environ.copy()
        env["GH_TOKEN"] = self.secret_store_token
        env["GH_PROMPT_DISABLED"] = "1"
        try:
            completed = subprocess.run(
                [
                    "gh",
                    "secret",
                    "set",
                    "TIKTOK_REFRESH_TOKEN",
                    "--repo",
                    self.repository,
                ],
                input=refresh_token,
                text=True,
                capture_output=True,
                check=False,
                timeout=30,
                env=env,
            )
        except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
            raise TikTokPublishError(
                f"Impossibile salvare il refresh token TikTok ({type(exc).__name__})"
            ) from None
        if completed.returncode != 0:
            raise TikTokPublishError(
                "Impossibile aggiornare il secret TIKTOK_REFRESH_TOKEN; "
                "verifica il permesso Actions secrets: write"
            )

    def _validate_privacy_level(self, access_token: str, privacy_level: str) -> None:
        result = self._post_json(
            self.CREATOR_INFO_URL, None, access_token, "lettura impostazioni creator"
        )
        options = result.get("data", {}).get("privacy_level_options", [])
        if privacy_level not in options:
            raise TikTokPublishError(
                "TIKTOK_PRIVACY_LEVEL non è tra le opzioni consentite dall'account"
            )

    def _upload_chunks(
        self,
        video_path: Path,
        upload_url: str,
        video_size: int,
        chunk_size: int,
        chunk_count: int,
    ) -> None:
        with video_path.open("rb") as video_file:
            for index in range(chunk_count):
                offset = index * chunk_size
                current_size = (
                    video_size - offset if index == chunk_count - 1 else chunk_size
                )
                chunk = video_file.read(current_size)
                if len(chunk) != current_size:
                    raise TikTokPublishError("Lettura incompleta del file MP4 durante l'upload")
                end = offset + current_size - 1
                request = urllib.request.Request(
                    upload_url,
                    data=chunk,
                    headers={
                        "Content-Type": "video/mp4",
                        "Content-Length": str(current_size),
                        "Content-Range": f"bytes {offset}-{end}/{video_size}",
                    },
                    method="PUT",
                )
                status_code, _ = self._open(request, "upload chunk", timeout=180)
                expected_status = 201 if index == chunk_count - 1 else 206
                if status_code != expected_status:
                    raise TikTokPublishError(
                        f"Upload chunk TikTok non riuscito (HTTP {status_code})"
                    )

    def _post_form(self, url: str, payload: dict, operation: str) -> dict:
        request = urllib.request.Request(
            url,
            data=urllib.parse.urlencode(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "Cache-Control": "no-cache",
            },
            method="POST",
        )
        return self._decode_json(self._open(request, operation), operation)

    def _post_json(
        self, url: str, payload: dict | None, access_token: str, operation: str
    ) -> dict:
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        request = urllib.request.Request(
            url,
            data=data,
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json; charset=UTF-8",
            },
            method="POST",
        )
        return self._decode_json(self._open(request, operation), operation)

    @staticmethod
    def _open(
        request: urllib.request.Request, operation: str, timeout: int = 30
    ) -> tuple[int, bytes]:
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.getcode(), response.read()
        except urllib.error.HTTPError as exc:
            raise TikTokPublishError(f"{operation} HTTP {exc.code}") from None
        except (urllib.error.URLError, OSError) as exc:
            raise TikTokPublishError(
                f"{operation} errore di rete ({type(exc).__name__})"
            ) from None

    @staticmethod
    def _decode_json(response: tuple[int, bytes], operation: str) -> dict:
        _, body = response
        try:
            result = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise TikTokPublishError(f"Risposta JSON non valida durante {operation}") from None
        if not isinstance(result, dict):
            raise TikTokPublishError(f"Risposta TikTok non valida durante {operation}")
        error = result.get("error")
        if isinstance(error, dict):
            code = error.get("code")
            if code not in (None, "ok"):
                raise TikTokPublishError(f"{operation} rifiutato da TikTok ({code})")
        elif error:
            raise TikTokPublishError(f"{operation} rifiutato da TikTok ({error})")
        return result

    @staticmethod
    def _is_tiktok_upload_url(upload_url: str) -> bool:
        parsed = urlsplit(upload_url)
        hostname = parsed.hostname or ""
        return (
            parsed.scheme == "https"
            and (hostname == "tiktokapis.com" or hostname.endswith(".tiktokapis.com"))
            and parsed.username is None
            and parsed.password is None
        )

    @staticmethod
    def _truncate_caption(caption: str, max_utf16_units: int = 2200) -> str:
        units = 0
        result = []
        for character in caption:
            character_units = 2 if ord(character) > 0xFFFF else 1
            if units + character_units > max_utf16_units:
                break
            result.append(character)
            units += character_units
        return "".join(result)
