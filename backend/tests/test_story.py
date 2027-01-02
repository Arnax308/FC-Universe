"""The transfer center, the career's chapters and the timeline."""

import os

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from fc_universe.api import story
from fc_universe.database import Base, get_db
from fc_universe.models import (
    Career, Club, Competition, ManagerSeasonHistory, Player, PlayerCompetitionStats, PlayerMove, Season, ShortlistEntry,
    TimelineEvent, Transfer,
)


@pytest.fixture
def api():
    """FC 27 career: 2026/27 at Milan, half of 2027/28 there and the rest at Chelsea."""
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    career = Career(name="Story", save_identifier="fc27:x", game_version="FC 27", team_id=5, manager_name="Me",
                    game_date=20280301)
    db.add(career)
    db.flush()
    cid = career.id
    seasons = {y: Season(career_id=cid, year=y, is_current=y == 2027) for y in (2026, 2027)}
    clubs = {k: Club(career_id=cid, game_id=g, name=n, league=lg) for k, g, n, lg in (
        ("milan", 47, "Milan", "Italy Serie A"), ("chelsea", 5, "Chelsea", "England Premier League"),
        ("psg", 73, "Paris Saint-Germain", "France Ligue 1"), ("free", 111592, "Free Agents", "Free Agents League"),
        ("canada", 111455, "Canada", "International"), ("youth", 112264, "Youth Squad [DO NOT USE]", "Youth Squad League"))}
    cup = Competition(career_id=cid, game_id=900, name="Coppa Italia", type="cup")
    db.add_all([*seasons.values(), *clubs.values(), cup])
    db.flush()

    def player(gid, name, overall, now, before=None, joined=None, **kw):
        p = Player(career_id=cid, game_id=gid, known_name=name, overall=overall, potential=overall, gender=0,
                   current_club_id=clubs[now].id, previous_club_id=clubs[before].id if before else None,
                   joined_on=joined, **kw)
        db.add(p)
        db.flush()
        return p

    star = player(1, "Antonio Nusa", 91, "chelsea", "psg", 20270716, birth_year=2005)
    kid = player(2, "Kid", 60, "psg", "free", 20270801, birth_year=2010)
    left = player(3, "Left Out", 70, "canada", "chelsea", 20270901)
    player(5, "Graduate", 50, "chelsea", "youth", 20270801)
    veteran = player(4, "Veteran", 80, "milan", "psg", 20200101)
    db.add_all([
        PlayerMove(career_id=cid, player_id=star.id, from_club_id=clubs["milan"].id, to_club_id=clubs["psg"].id,
                   joined_on=20260801, left_on=20270716),
        # The same move noticed between two syncs, with its fee
        Transfer(career_id=cid, season_id=seasons[2027].id, player_id=star.id, from_club_id=clubs["psg"].id,
                 to_club_id=clubs["chelsea"].id, type="buy", fee=56e6),
        Transfer(career_id=cid, season_id=seasons[2027].id, player_id=veteran.id, from_club_id=clubs["milan"].id,
                 to_club_id=clubs["psg"].id, type="loan", fee=0),
        PlayerCompetitionStats(career_id=cid, player_id=star.id, season_id=seasons[2027].id, comp_obj_id=1,
                               competition_name="England Premier League", competition_type="league",
                               club_id=clubs["chelsea"].id, appearances=20, goals=12),
        ShortlistEntry(career_id=cid, player_id=kid.id, history=[], honours=[]),
        TimelineEvent(career_id=cid, season_id=seasons[2026].id, event_type="trophy", related_club_id=clubs["milan"].id,
                      related_competition_id=cup.id, description="Milan have won the Coppa Italia", gender=0),
    ])
    for number, club, matches, extra in ((1, "milan", 50, dict(big_sell_player="Nusa", big_sell_amount=30_000_000)),
                                         (2, "milan", 20, dict(big_buy_player="Forbs", big_buy_amount=9_000_000)),
                                         (2, "chelsea", 15, {})):
        db.add(ManagerSeasonHistory(career_id=cid, season_id=seasons[2025 + number].id, club_id=clubs[club].id,
                                    club_game_id=clubs[club].game_id, season_number=number, matches=matches, wins=10,
                                    table_position=2, **extra))
    db.commit()
    app = FastAPI()
    app.include_router(story.router)
    app.dependency_overrides[get_db] = lambda: db
    story.career_deals.__globals__["_cache"].clear()
    client = TestClient(app)
    client.url, client.clubs = f"/careers/{cid}", clubs
    yield client
    db.close()


def test_transfer_center(api):
    got = api.get(f"{api.url}/deals").json()
    assert [(d["name"], d["fee"], d["type"], d["mine"]) for d in got["deals"]] == [
        ("Antonio Nusa", 56e6, "buy", "in"), ("Antonio Nusa", 30e6, "buy", "out"),  # fee from the season history
        ("Forbs", 9e6, "buy", "in"), ("Veteran", None, "loan", "out"),
        ("Left Out", None, "release", "out"),  # only a national team left: without a club
        ("Kid", None, "free", None), ("Graduate", None, "youth", "in")]
    assert got["record"]["name"] == "Antonio Nusa" and got["with_fee"] == 3
    assert got["deals"][5]["from_club"] is None and got["deals"][4]["to_club"] is None
    assert [d["name"] for d in got["shortlist"]] == ["Kid"] and got["shortlist"][0]["starred"]

    def names(**params):
        return [d["name"] for d in api.get(f"{api.url}/deals", params=params).json()["deals"]]

    assert names(sort="youngest")[0] == "Kid"
    assert names(sort="newest")[0] == "Left Out"
    assert names(season=2026) == ["Antonio Nusa"]
    assert names(q="chelsea") == ["Antonio Nusa", "Left Out", "Graduate"]
    assert names(club_id=api.clubs["free"].id) == [] and len(names(club_id=api.clubs["psg"].id)) == 4
    assert names(mine=True, type="loan") == ["Veteran"]
    # The shortlist stays on top whatever is filtered
    assert api.get(f"{api.url}/deals", params={"q": "nobody"}).json()["shortlist"]


def test_every_season_at_every_club_is_a_chapter(api):
    career = api.get(f"{api.url}/chapters").json()
    assert (career["signing"]["name"], career["signing"]["fee"]) == ("Antonio Nusa", 56e6)
    assert (career["legends"]["goals"]["player"]["name"], career["legends"]["goals"]["value"]) == ("Antonio Nusa", 12)
    got = career["chapters"]
    assert [(c["season_label"], c["club"]["name"], c["left_midseason"], c["joined_midseason"]) for c in got] == [
        ("2027/28", "Chelsea", False, True), ("2027/28", "Milan", True, False), ("2026/27", "Milan", False, False)]
    assert [len(c["trophies"]) for c in got] == [0, 0, 1]

    def chapter(year, club):
        return api.get(f"{api.url}/chapters/{year}/{api.clubs[club].id}")

    now = chapter(2027, "chelsea").json()
    assert [(e["player"]["name"], e["goals"]) for e in now["squad"]] == [("Antonio Nusa", 12)]
    assert {d["name"] for d in now["signings"]} == {"Antonio Nusa", "Graduate"}
    assert now["riser"] is None  # no ratings on file yet
    before = chapter(2026, "milan").json()
    assert before["squad"] == [] and [p["name"] for p in before["squad_then"]] == ["Veteran"]
    assert [d["name"] for d in before["departures"]] == ["Antonio Nusa"]
    assert chapter(2026, "chelsea").status_code == 404


def test_timeline_keeps_every_season(api):
    got = api.get(f"{api.url}/story").json()["seasons"]
    assert [(s["season_label"], [c["club"]["name"] for c in s["spells"]]) for s in got] == [
        ("2027/28", ["Milan", "Chelsea"]), ("2026/27", ["Milan"])]
    assert [(c["name"], c["mine"]) for c in got[1]["champions"]] == [("Coppa Italia", True)]
    assert [d["name"] for d in got[0]["your_deals"]] == ["Antonio Nusa", "Forbs", "Veteran", "Left Out", "Graduate"]
    assert api.get(f"{api.url}/story", params={"gender": 1}).json()["seasons"][1]["champions"] == []


def test_trophy_pictures_change_address_with_the_file(tmp_path, monkeypatch):
    from fc_universe.api import common

    monkeypatch.setattr(common, "TROPHY_PICTURES", tmp_path)
    picture = tmp_path / "ucl.png"
    seen = set()
    for changed in (1000, 2000):  # a browser keeps the old picture for as long as the address stays the same
        picture.write_bytes(b"png")
        os.utime(picture, (changed, changed))
        common.trophy_picture.cache_clear()
        seen.add(common.resolve_trophy_icon("UEFA Champions League"))
    common.trophy_picture.cache_clear()
    assert seen == {"/api/images/trophy/ucl?v=1000", "/api/images/trophy/ucl?v=2000"}
