import hashlib
import os
import re
import time
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, Response

router = APIRouter(tags=["images"])


@lru_cache
def client():
    """One client for every download, so connections are reused. Loaded with the first download:
    most starts have every picture on disk already."""
    import httpx

    # IPv4 only, to prevent 30-second IPv6 DNS resolution timeouts on Windows
    return httpx.AsyncClient(transport=httpx.AsyncHTTPTransport(local_address="0.0.0.0"), timeout=10.0)


# Disk-based image cache directories
CACHE_DIR = Path(__file__).parent.parent / "data" / "image_cache"
PLAYER_CACHE = CACHE_DIR / "players"
CLUB_CACHE = CACHE_DIR / "clubs"
TROPHY_CACHE = CACHE_DIR / "trophies"
for _d in (PLAYER_CACHE, CLUB_CACHE, TROPHY_CACHE):
    _d.mkdir(parents=True, exist_ok=True)
TROPHY_ASSETS = Path(__file__).resolve().parents[4] / "frontend" / "public" / "assets" / "trophies"

CACHE_HEADERS = {"Cache-Control": "public, max-age=604800"}  # 7 days
# Pictures the CDNs don't have are noted on disk (an empty .miss file), so a page full of players
# without a photo doesn't wait for two CDNs again after every start.
MISS_TTL_SECONDS = 7 * 24 * 3600


SIGNATURES = (b"\x89PNG", b"\xff\xd8\xff", b"GIF8", b"RIFF")
# The grey head the picture sites send for players they have no photo of
NO_PHOTO = {"4684cd677509cc672cfe355a66aa9496", "00153464a7b93b4ea7b6b94b8cf01538", "393ffa3b31e3dee7d232591841b2fb74"}


def is_picture(content: bytes) -> bool:
    """False for error pages sent as an image and for the "no photo" pictures."""
    return content.startswith(SIGNATURES) and hashlib.md5(content).hexdigest() not in NO_PHOTO


async def _fetch_and_cache(cache_path: Path, urls: list[str]) -> Response:
    """Serve from disk cache, else try each CDN URL in order and cache the first image."""
    if cache_path.exists() and is_picture(cache_path.read_bytes()):
        return FileResponse(path=str(cache_path), media_type="image/png", headers=CACHE_HEADERS)

    missed = cache_path.with_suffix(".miss")
    if missed.exists() and time.time() - missed.stat().st_mtime < MISS_TTL_SECONDS:
        raise HTTPException(status_code=404, detail="Image not found")

    answered = True
    for url in urls:
        try:
            response = await client().get(url, headers={"User-Agent": "Mozilla/5.0"})
        except Exception:
            answered = False
            continue
        if response.status_code == 200 and is_picture(response.content):
            cache_path.write_bytes(response.content)
            return Response(content=response.content, media_type="image/png", headers=CACHE_HEADERS)

    missed.touch()
    if not answered:  # no internet, perhaps: ask again in ten minutes
        ask_again = time.time() - MISS_TTL_SECONDS + 600
        os.utime(missed, (ask_again, ask_again))
    # A 404 (not a placeholder image) lets the frontend draw its own styled fallback.
    raise HTTPException(status_code=404, detail="Image not found")


@router.get("/images/player/{game_id}")
async def get_player_image(game_id: int):
    padded = str(game_id).zfill(6)
    urls = [
        f"https://cdn.sofifa.net/players/{padded[:3]}/{padded[3:6]}/26_120.png",
        f"https://cdn.futwiz.com/assets/img/fc25/faces/{game_id}.png",
        f"https://cdn.sofifa.net/players/{padded[:3]}/{padded[3:6]}/25_120.png",
    ]
    return await _fetch_and_cache(PLAYER_CACHE / f"{game_id}.png", urls)


@router.get("/images/club/{team_id}")
async def get_club_image(team_id: int):
    urls = [
        f"https://cdn.futwiz.com/assets/img/fc25/badges/{team_id}.png",
        f"https://cdn.sofifa.net/meta/team/{team_id}/120.png",
    ]
    return await _fetch_and_cache(CLUB_CACHE / f"{team_id}.png", urls)


@router.get("/images/trophy/{name}")
async def get_trophy_image(name: str):
    if not re.fullmatch(r"[a-z0-9_]+", name):
        raise HTTPException(status_code=404, detail="Trophy image not found")
    for path in (TROPHY_CACHE / f"{name}.png", TROPHY_ASSETS / f"{name}.png"):
        if path.exists():
            return FileResponse(path=str(path), media_type="image/png", headers=CACHE_HEADERS)
    raise HTTPException(status_code=404, detail="Trophy image not found")
