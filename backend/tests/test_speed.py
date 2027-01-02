"""What keeps the app quick must never show old numbers."""

import json
import threading
import time

from fastapi import APIRouter, Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from fc_universe.api.remember import remembered
from fc_universe.main import Pages
from fc_universe.services import sync_process
from fc_universe.services.kept import Kept


def test_answers_are_remembered_until_the_database_changes(tmp_path):
    url = f"sqlite:///{tmp_path / 'db.sqlite'}"
    engine, elsewhere = create_engine(url), create_engine(url)  # the sync writes from a program of its own
    with elsewhere.begin() as db:
        db.execute(text("PRAGMA journal_mode=WAL"))
        db.execute(text("CREATE TABLE goals (n INTEGER)"))
    asked, router = [], APIRouter()

    def session():
        with sessionmaker(engine)() as db:
            yield db

    @remembered(router.get("/goals"))
    def goals(least: int = 0, db=Depends(session)):
        asked.append(least)
        return {1: db.execute(text("SELECT count(*) FROM goals WHERE n >= :n"), {"n": least}).scalar()}

    app = FastAPI()
    app.include_router(router)
    api = TestClient(app)
    assert [api.get("/goals").json(), api.get("/goals").json(), api.get("/goals?least=5").json()] == [{"1": 0}] * 3
    assert asked == [0, 5]
    with elsewhere.begin() as db:
        db.execute(text("INSERT INTO goals VALUES (3)"))
    assert api.get("/goals").json() == {"1": 1}
    with engine.begin() as db:
        db.execute(text("INSERT INTO goals VALUES (7)"))
    assert [api.get("/goals").json(), api.get("/goals?least=5").json()] == [{"1": 2}, {"1": 1}]


def test_two_visitors_share_one_calculation():
    kept, done, got = Kept(), [], []

    def work_out():
        time.sleep(0.1)
        done.append(1)
        return len(done)

    visitors = [threading.Thread(target=lambda: got.append(kept.get(1, "monday", work_out))) for _ in range(4)]
    for v in visitors:
        v.start()
    for v in visitors:
        v.join()
    assert got == [1] * 4
    assert kept.get(1, "tuesday", work_out) == 2


def test_pages_and_how_long_browsers_keep_them(tmp_path):
    (tmp_path / "static").mkdir()
    (tmp_path / "index.html").write_text("<p>FC Universe</p>")
    (tmp_path / "static" / "index-a1.js").write_text("1")
    app = FastAPI()
    app.mount("/", Pages(directory=tmp_path, html=True))
    api = TestClient(app)
    for address in ("/", "/clubs/12"):
        answer = api.get(address)
        assert (answer.text, answer.headers["cache-control"]) == ("<p>FC Universe</p>", "no-cache")
    assert "immutable" in api.get("/static/index-a1.js").headers["cache-control"]
    assert api.get("/static/index-a1.js").headers["content-type"].startswith("text/javascript")
    assert api.get("/api/nothing").status_code == api.get("/static/gone.js").status_code == 404


def test_saves_are_synced_in_a_process_of_their_own(tmp_path, monkeypatch):
    monkeypatch.setenv("FC_UNIVERSE_DATABASE_URL", f"sqlite:///{tmp_path / 'db.sqlite'}")
    monkeypatch.setenv("FC_UNIVERSE_SAVE_DIRECTORY", str(tmp_path))
    monkeypatch.setenv("FC_UNIVERSE_FC27_SAVE_DIRECTORY", str(tmp_path / "none"))
    found = sync_process.sync_saves()
    assert json.dumps(found) == '{"synced": [], "failed": [], "removed": []}'
