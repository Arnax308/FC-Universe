"""Every career into one file, and back again."""

import pytest
from test_story import api  # noqa: F401  (a small career at Milan and Chelsea)

from fc_universe.api import backup, story
from fc_universe.database import get_db
from fc_universe.models import Career, Club, Player, ShortlistEntry, TimelineEvent
from fc_universe.services import backup as service
from fc_universe.services.career_admin import delete_career

FILE = {"Content-Type": "application/octet-stream"}


@pytest.fixture
def app(api):  # noqa: F811
    api.app.include_router(backup.router)
    db = api.app.dependency_overrides[get_db]()
    career = db.query(Career).one()
    chelsea, psg = api.clubs["chelsea"].id, api.clubs["psg"].id
    db.add(TimelineEvent(career_id=career.id, event_type="transfer", event_key=f"transfer:1:{psg}:{chelsea}:2027",
                         description="A move", gender=0))
    db.query(ShortlistEntry).update({"history": [{"date": 1, "overall": 60, "potential": 60, "club_id": psg}],
                                     "honours": [f"Some Cup|{psg}|2026/27"]})
    db.commit()
    api.db = db
    return api


def opened(app, content=None):
    content = content or app.get("/backup").content
    return app.post("/backup/open", content=content, headers=FILE)


def everything(app):
    deals = app.get(f"/careers/{app.db.query(Career.id).scalar()}/deals").json()["deals"]
    return [(d["name"], d["fee"], d["type"], d["mine"]) for d in deals]


def test_a_deleted_career_comes_back_whole(app):
    before, file = everything(app), app.get("/backup").content
    delete_career(app.db, app.db.query(Career).one())
    app.db.add(Career(id=1, name="Another", save_identifier="other"))  # took its old place
    app.db.commit()

    got = opened(app, file).json()
    assert [(c["name"], c["state"], c["seasons"], c["team"]["name"]) for c in got["careers"]] == [("Story", "missing", 2, "Chelsea")]
    done = app.post("/backup/restore", json={"token": got["token"], "careers": [got["careers"][0]["id"]]}).json()["restored"]

    career = app.db.query(Career).filter(Career.name == "Story").one()
    assert done == [{"id": career.id, "name": "Story", "replaced": None}]
    assert career.is_preserved  # no save left to sync from, so the next sync mustn't clear it away
    story.career_deals.__globals__["_cache"].clear()
    app.db.query(Career).filter(Career.name == "Another").delete()
    assert everything(app) == before

    club = {c.name: c.id for c in app.db.query(Club).filter(Club.career_id == career.id)}
    event = app.db.query(TimelineEvent).filter(TimelineEvent.event_type == "transfer").one()
    assert event.event_key == f"transfer:1:{club['Paris Saint-Germain']}:{club['Chelsea']}:2027"
    entry = app.db.query(ShortlistEntry).one()
    assert app.db.get(Player, entry.player_id).known_name == "Kid"
    assert entry.history[0]["club_id"] == club["Paris Saint-Germain"]
    assert entry.honours == [f"Some Cup|{club['Paris Saint-Germain']}|2026/27"]


def test_a_career_is_replaced_not_doubled(app):
    got = opened(app).json()
    assert got["careers"][0]["state"] == "same"
    app.db.query(Career).update({"game_date": 20290101})
    app.db.query(Player).filter(Player.known_name == "Kid").update({"overall": 99})
    app.db.commit()
    again = opened(app).json()["careers"][0]  # a fresh backup
    assert again["state"] == "same"

    got = opened(app, None).json()
    app.db.query(Career).update({"game_date": 20300101})
    app.db.query(Player).filter(Player.known_name == "Kid").update({"overall": 50})
    app.db.commit()
    old = app.db.query(Career.id).scalar()
    done = app.post("/backup/restore", json={"token": got["token"], "careers": [got["careers"][0]["id"]]}).json()["restored"]
    assert done[0]["replaced"] == old != done[0]["id"]
    assert app.db.query(Career).count() == 1
    assert app.db.query(Player.overall).filter(Player.known_name == "Kid").all() == [(99,)]


def test_a_failed_restore_changes_nothing(app, monkeypatch):
    got = opened(app).json()
    before = everything(app)

    def stop(*_):
        raise RuntimeError("power cut")
    monkeypatch.setattr(service, "_move_hidden_ids", stop)
    with pytest.raises(RuntimeError):
        app.post("/backup/restore", json={"token": got["token"], "careers": [got["careers"][0]["id"]]})
    assert app.db.query(Career).count() == 1 and everything(app) == before
    monkeypatch.undo()
    assert app.post("/backup/restore", json={"token": got["token"], "careers": [got["careers"][0]["id"]]}).status_code == 200


def test_other_files_are_turned_away(app):
    assert opened(app, b"not a zip").status_code == 400
    assert opened(app, app.get("/backup").content[:3000]).status_code == 400
    assert app.post("/backup/open", content=b"x", headers={"Content-Type": "text/plain"}).status_code == 415
    assert app.post("/backup/restore", json={"token": "..", "careers": [1]}).status_code == 410
