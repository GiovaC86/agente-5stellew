#!/usr/bin/env python3
"""Scarica dalla release "video-sorgenti" il video da montare (anche se la release è una bozza)."""
import json
import os
import subprocess
import sys
from pathlib import Path

RELEASE = "video-sorgenti"
EXTENSIONS = {".mp4", ".mov", ".m4v"}


def choose_asset(releases: list, wanted: str) -> dict:
    release = next((r for r in releases if RELEASE in (r.get("tag_name"), r.get("name"))), None)
    if release is None:
        raise SystemExit(f'::error::Manca la release "{RELEASE}": creala e allega il video.')
    videos = [a for a in release["assets"] if Path(a["name"]).suffix.lower() in EXTENSIONS]
    names = ", ".join(a["name"] for a in videos) or "nessuno"
    if wanted:
        # GitHub sostituisce gli spazi con punti nei nomi degli allegati.
        match = [a for a in videos if a["name"] in (wanted, wanted.replace(" ", "."))]
        if not match:
            raise SystemExit(f'::error::File "{wanted}" non trovato. Video disponibili: {names}')
        return match[0]
    if len(videos) != 1:
        raise SystemExit(f"::error::Indica il nome del file. Video disponibili: {names}")
    return videos[0]


def main() -> None:
    repo = os.environ["GITHUB_REPOSITORY"]
    listing = subprocess.run(
        ["gh", "api", f"repos/{repo}/releases?per_page=100"], check=True, capture_output=True, text=True
    )
    asset = choose_asset(json.loads(listing.stdout), os.environ.get("NOME_FILE", "").strip())
    target = Path("data/input") / asset["name"]
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("wb") as handle:
        subprocess.run(
            ["gh", "api", "-H", "Accept: application/octet-stream",
             f"repos/{repo}/releases/assets/{asset['id']}"],
            check=True, stdout=handle,
        )
    if target.stat().st_size != asset["size"]:
        raise SystemExit("::error::Download incompleto del video sorgente")
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
        out.write(f"path={target}\n")
    print(f"Video sorgente: {asset['name']} ({asset['size']} byte)")


if __name__ == "__main__":
    sys.exit(main())
