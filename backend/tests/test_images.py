"""Player faces and club badges: what counts as a picture."""

import asyncio
from types import SimpleNamespace as NS

import pytest
from fastapi import HTTPException

from fc_universe.api import images

PNG = b"\x89PNG real photo"
ERROR_PAGE = b"\r\n<!DOCTYPE html><html></html>"


def test_error_pages_and_blank_heads_are_skipped(tmp_path, monkeypatch):
    blank = b"\x89PNG blank head"
    monkeypatch.setattr(images, "NO_PHOTO", {images.hashlib.md5(blank).hexdigest()})
    sent = {"a": blank, "b": ERROR_PAGE, "c": PNG}

    async def get(url, headers):
        return NS(status_code=200, content=sent[url])

    monkeypatch.setattr(images, "client", NS(get=get))
    file = tmp_path / "1.png"
    file.write_bytes(ERROR_PAGE)  # saved by an older version
    assert asyncio.run(images._fetch_and_cache(file, ["a", "b", "c"])).body == PNG
    assert file.read_bytes() == PNG
    with pytest.raises(HTTPException):
        asyncio.run(images._fetch_and_cache(tmp_path / "2.png", ["a", "b"]))
    assert not (tmp_path / "2.png").exists()
