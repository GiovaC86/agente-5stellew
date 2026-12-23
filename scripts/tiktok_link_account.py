#!/usr/bin/env python3
"""Collega l'account TikTok: scambia il codice OAuth e salva il refresh token nei secrets GitHub."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.agent.tiktok_publisher import TikTokContentPostingClient, TikTokPublishError  # noqa: E402

REDIRECT_URI = "https://giovac86.github.io/agente-5stellew/tiktok-demo.html"
REQUIRED = ("TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET", "TIKTOK_REFRESH_TOKEN_STORE_TOKEN")


def mask(value: str) -> None:
    """Nasconde il valore nei log, che nel repository pubblico sono visibili a tutti."""
    if value:
        escaped = value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        print(f"::add-mask::{escaped}", flush=True)


def read_code(event_path: str) -> str:
    """Legge il codice dal file dell'evento, così non compare tra le variabili stampate nel log."""
    event = json.loads(Path(event_path).read_text(encoding="utf-8"))
    raw = str((event.get("inputs") or {}).get("codice") or "").strip()
    mask(raw)
    if raw.startswith("https://"):
        raw = parse_qs(urlsplit(raw).query).get("code", [""])[0]
        mask(raw)
    if not raw or re.search(r"\s", raw):
        raise TikTokPublishError("Codice mancante o non valido: copialo di nuovo dalla pagina di collegamento")
    return raw


def check_store_token(repository: str, token: str) -> None:
    """Verifica l'accesso ai secrets prima di consumare il codice, che vale una volta sola."""
    result = subprocess.run(
        ["gh", "api", f"repos/{repository}/actions/secrets/public-key", "--silent"],
        env={**os.environ, "GH_TOKEN": token, "GH_PROMPT_DISABLED": "1"},
        capture_output=True, text=True, timeout=30, check=False,
    )
    if result.returncode != 0:
        raise TikTokPublishError(
            "TIKTOK_REFRESH_TOKEN_STORE_TOKEN non può accedere ai secrets: controlla che non sia scaduto "
            "e che abbia il permesso Secrets: Read and write su questo repository"
        )


def link_account(code: str, client: TikTokContentPostingClient) -> None:
    result = client._post_form(
        client.TOKEN_URL,
        {
            "client_key": client.client_key,
            "client_secret": client.client_secret,
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": REDIRECT_URI,
        },
        "scambio del codice",
    )
    access_token, refresh_token = result.get("access_token"), result.get("refresh_token")
    for value in (access_token, refresh_token):
        mask(value if isinstance(value, str) else "")
    if not isinstance(refresh_token, str) or not refresh_token:
        raise TikTokPublishError("TikTok non ha restituito il refresh token")
    if "video.upload" not in re.split(r"[,\s]+", str(result.get("scope", ""))):
        raise TikTokPublishError(
            "Manca il permesso video.upload: ripeti il collegamento lasciando attive tutte le autorizzazioni"
        )
    client._persist_rotated_refresh_token(refresh_token)


def main() -> int:
    try:
        code = read_code(os.environ["GITHUB_EVENT_PATH"])
        values = {name: os.environ.get(name, "").strip() for name in REQUIRED}
        missing = [name for name, value in values.items() if not value]
        if missing:
            raise TikTokPublishError(f"Secrets mancanti su GitHub: {', '.join(missing)}")
        repository = os.environ["GITHUB_REPOSITORY"]
        check_store_token(repository, values["TIKTOK_REFRESH_TOKEN_STORE_TOKEN"])
        link_account(code, TikTokContentPostingClient(
            values["TIKTOK_CLIENT_KEY"], values["TIKTOK_CLIENT_SECRET"], "",
            values["TIKTOK_REFRESH_TOKEN_STORE_TOKEN"], repository,
        ))
    except TikTokPublishError as exc:
        print(f"::error::{exc}. Se il codice è scaduto o già usato, generane uno nuovo.")
        return 1
    print("::notice::Account TikTok collegato: ora puoi inviare i reel come bozze.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
