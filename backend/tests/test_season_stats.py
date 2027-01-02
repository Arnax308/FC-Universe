"""This season's player stats, packed inside the competition engine."""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from fc_universe.database import Base
from fc_universe.models import Career, Club, Competition, Player, PlayerCompetitionStats, Season
from fc_universe.parser.compengine import SEASON_STATS, read_season_stats
from fc_universe.parser.managers import STAT_GOALS
from fc_universe.services.career_stats import CareerStatsMixin

LINE = {"team_id": 5, "player_id": 260592, "comp_obj_id": 818, "minutes": 1351, "rating_sum": 1483, "goals": 20,
        "assists": 5, "yellow_cards": 1, "red_cards": 1, "appearances": 19, "clean_sheets": 0}


def record(layout, **values):
    bits = 0
    for field, value in values.items():
        offset, width = layout.fields[field]
        bits |= (value + (field in ("team_id", "player_id"))) << offset
        assert value < 1 << width
    return b"\x01" + bits.to_bytes(layout.size - 1, "little")


@pytest.mark.parametrize("layout", SEASON_STATS, ids=lambda x: str(x.size))
def test_reads_every_used_line(layout):
    empty = b"\x01" + bytes(layout.size - 1)
    goalless = {**LINE, "goals": 0, "assists": 0, "player_id": 192119, "clean_sheets": 9, "comp_obj_id": 135}
    unused = {**LINE, "appearances": 0, "rating_sum": 0}
    table = b"".join([record(layout, **LINE), record(layout, **goalless), record(layout, **unused)]) + empty * 600
    header = layout.header + ((603).to_bytes(4, "little") if layout.counted else b"")
    rows = read_season_stats(b"\x07" * 500 + header + table + b"\0" * 300)
    assert [r["player_id"] for r in rows] == [260592, 192119]
    assert rows[0] == {"team_id": 5, "player_id": 260592, "comp_obj_id": 818, "goals": 20, "assists": 5,
                       "yellow_cards": 1, "red_cards": 1, "appearances": 19, "clean_sheets": 0, "avg_rating": 7.81}
    assert rows[1]["clean_sheets"] == 9 and rows[1]["comp_obj_id"] == 135


def test_a_save_without_the_table_has_no_lines():
    assert read_season_stats(b"\x01" * 5000) == []


@pytest.fixture
def importer():
    """An importer in the 2031/32 season that knows one league (818) and two players."""
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    career = Career(name="Story", save_identifier="x", game_version="FC 26")
    db.add(career)
    db.flush()
    seasons = {y: Season(career_id=career.id, year=y, is_current=y == 2031) for y in (2030, 2031)}
    league = Competition(career_id=career.id, game_id=13, name="Premier League", type="league")
    clubs = {t: Club(career_id=career.id, game_id=t, name=f"Club {t}") for t in (5, 10)}
    players = {i: Player(career_id=career.id, game_id=i, position="ST") for i in (1, 2)}
    db.add_all([*seasons.values(), league, *clubs.values(), *players.values()])
    db.flush()
    me = CareerStatsMixin()
    me.db, me.career, me.seasons, me.current_year, me.clubs = db, career, seasons, 2031, clubs
    me._players, me.compobj_to_comp, me.comps, me.player_links = players, {818: league}, {13: league}, {}
    yield me
    db.close()


def line(player, team, **values):
    return {"player_id": player, "team_id": team, "comp_obj_id": 818, "appearances": 0, "goals": 0, "assists": 0,
            "clean_sheets": 0, "yellow_cards": 0, "red_cards": 0, "avg_rating": None, **values}


def stored(me, year):
    return {r.player_id: r for r in me.db.query(PlayerCompetitionStats).filter_by(season_id=me.seasons[year].id)}


def test_this_season_is_kept_and_a_later_top_20_only_corrects_it(importer):
    me, (one, two) = importer, (importer._players[1].id, importer._players[2].id)
    engine = {"fixtures": [{"comp_obj_id": 818, "date": 20320408}]}
    me._ingest_season_stats([line(1, 5, appearances=10, goals=4, avg_rating=7.0),
                             line(1, 10, appearances=30, goals=6, avg_rating=8.0),
                             line(2, 5, appearances=12, assists=3)], engine)
    rows = stored(me, 2031)
    assert (rows[one].goals, rows[one].appearances, rows[one].avg_rating) == (10, 40, 7.75)
    assert rows[one].club_id == me.clubs[10].id  # the club they played most for
    assert rows[two].assists == 3

    # Season over: FC 26 now lists only the top scorers
    me.seasons[2032], me.current_year = me.seasons[2031], 2032
    me._ingest_leaderboards({818: {STAT_GOALS: [(1, 41, 11)]}})
    rows = stored(me, 2031)
    assert (rows[one].goals, rows[one].appearances, rows[one].avg_rating) == (11, 41, 7.75)
    assert (rows[two].appearances, rows[two].assists) == (12, 3)


def test_last_seasons_leftovers_are_not_this_season(importer):
    importer._ingest_season_stats([line(1, 5, appearances=38, goals=20)],
                                  {"fixtures": [{"comp_obj_id": 818, "date": 20310525}]})
    assert stored(importer, 2031) == {}
