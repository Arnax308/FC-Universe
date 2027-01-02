"""Rating history: what a sync keeps, and how much a squad grew."""

from datetime import datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from fc_universe.api import clubs
from fc_universe.database import Base, get_db
from fc_universe.models import Career, Club, Player, PlayerRating, Season
from fc_universe.services import growth
from fc_universe.services.career_admin import delete_career


@pytest.fixture
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    yield session
    session.close()


@pytest.fixture
def career(db):
    """FC 27 career in its second season, with a star and an academy player."""
    career = Career(name="Growth", save_identifier="fc27:g", game_version="FC 27", game_date=20271001)
    db.add(career)
    db.flush()
    club = Club(career_id=career.id, game_id=5, name="Chelsea")
    db.add_all([club, Season(career_id=career.id, year=2027, is_current=True)])
    db.flush()
    for gid, overall, joined in ((1, 80, 20200101), (400001, 60, 20270915)):
        db.add(Player(career_id=career.id, game_id=gid, known_name=f"P{gid}", overall=overall, potential=90,
                      current_club_id=club.id, joined_on=joined, gender=0))
    db.commit()
    return career


def sync(db, career, today, ratings, season_start=(), season=2027):
    """What an import does: overwrite the ratings, then record them."""
    players = {p.game_id: p for p in db.query(Player)}
    before = {p.id: (p.overall, p.potential) for p in players.values()}
    for gid, overall in ratings.items():
        players[gid].overall = overall
    db.flush()
    rows = [{"ykFq": gid, "VvuV": overall} for gid, overall in season_start]
    added = growth.record_ratings(db, career, before, career.game_date, rows, season, today)
    career.game_date = today
    db.commit()
    return added


def history(db, gid):
    return [(r.date, r.overall) for r in db.query(PlayerRating).join(Player, Player.id == PlayerRating.player_id).filter(
        Player.game_id == gid).order_by(PlayerRating.date)]


def test_ratings_are_kept_from_the_last_sync_on(db, career):
    sync(db, career, 20271201, {1: 82}, season_start=[(1, 79), (400001, 58)])
    assert history(db, 1) == [(20270701, 79), (20271001, 80), (20271201, 82)]
    # Signed after the season began: their first rating belongs to the day they joined
    assert history(db, 400001) == [(20270915, 58), (20271001, 60)]
    assert sync(db, career, 20271201, {}, season_start=[(1, 79), (400001, 58)]) == 0  # the same save again
    assert sync(db, career, 20280115, {1: 82}) == 0  # nobody changed
    sync(db, career, 20280201, {1: 81})
    assert history(db, 1)[-1] == (20280201, 81)


def test_loading_an_older_save_keeps_what_came_later(db, career):
    sync(db, career, 20280301, {1: 85})
    sync(db, career, 20271101, {1: 80})
    assert history(db, 1) == [(20271001, 80), (20280301, 85)]
    star = db.query(Player).filter(Player.game_id == 1).one()
    assert growth.player_growth(db, career, star) == [
        {"date": 20271001, "overall": 80}, {"date": 20271101, "overall": 80}]


def test_the_squad_file_fills_in_the_start_of_a_career(db, career, monkeypatch, tmp_path):
    for name in ("Squads20261001120000123", "Squads20261120120000123", "Squads20261231120000123", "FutSquads20261121120000123"):
        (tmp_path / name).write_bytes(b"")
    career.save_file_path, career.created_at = str(tmp_path / "CmMgrC1"), datetime(2026, 12, 1)
    assert growth.squad_file_for(career).name == "Squads20261120120000123"  # the last one before the career
    monkeypatch.setattr(growth, "_squad_file_ratings", lambda *a: {1: (74, 88), 400001: (50, 50), 9: (60, 60)})
    sync(db, career, 20271201, {1: 82})
    assert history(db, 1)[0] == (20260701, 74)
    assert history(db, 400001) == [(20271001, 60)]  # the game reuses ids of made-up players
    assert sync(db, career, 20271201, {}) == 0


def test_a_career_seen_from_its_first_weeks_needs_no_squad_file(db, career, monkeypatch):
    monkeypatch.setattr(growth, "squad_file_for", lambda c: pytest.fail("not needed"))
    career.game_date = 20260715
    sync(db, career, 20260720, {1: 80}, season=2026)
    sync(db, career, 20271201, {1: 84})
    assert history(db, 1) == [(20260715, 80), (20271201, 84)]


def test_squad_growth_this_season_and_since_the_start(db, career):
    star, kid = (p.id for p in db.query(Player).order_by(Player.game_id))
    db.add_all([PlayerRating(player_id=star, date=d, overall=o) for d, o in ((20260701, 70), (20270801, 77))])
    db.add(PlayerRating(player_id=kid, date=20270915, overall=61))
    db.commit()
    app = FastAPI()
    app.include_router(clubs.router)
    app.dependency_overrides[get_db] = lambda: db
    club = db.query(Club).one()
    url = f"/careers/{career.id}/clubs/{club.id}/growth"

    def gains():
        return {p["player"]["game_id"]: (p["season"]["gain"], p["season"]["date"], p["career"]["gain"])
                for p in TestClient(app).get(url).json()["players"]}

    # A rating from a year earlier says nothing about this season, so the first one in it counts
    assert gains() == {1: (3, 20270801, 10), 400001: (-1, 20270915, -1)}
    db.add(PlayerRating(player_id=star, date=20270601, overall=75))
    db.commit()
    assert gains()[1] == (5, 20270601, 10)


def test_the_best_riser_of_a_season(db, career):
    star, kid = (p.id for p in db.query(Player).order_by(Player.game_id))
    career.game_date = 20290301
    for pid, ratings in ((star, ((20270701, 80), (20280201, 83), (20290101, 90))), (kid, ((20270915, 60), (20280701, 65)))):
        db.add_all([PlayerRating(player_id=pid, date=d, overall=o) for d, o in ratings])
    db.commit()
    assert growth.best_riser(db, career, [star, kid], 2027) == (kid, 60, 65)  # what came after it doesn't count
    assert growth.best_riser(db, career, [star], 2027) == (star, 80, 83)
    assert growth.best_riser(db, career, [star, kid], 2026) is None


def test_deleting_a_career_takes_its_ratings_along(db, career):
    sync(db, career, 20271201, {1: 82})
    delete_career(db, career)
    assert db.query(PlayerRating).count() == 0
