"""The hall of fame: picking the best eleven, and who holds which record."""

from itertools import permutations

from test_story import api  # noqa: F401  (the same career: 2026/27 at Milan, then Chelsea)

from fc_universe.api.hall import hall_of_fame
from fc_universe.database import get_db
from fc_universe.models import (
    Competition, CompetitionFixture, ManagerSeasonHistory, PlayerRating, Season,
)
from fc_universe.services.best_xi import FORMATIONS, assign, fit, line_up


def test_assign_finds_the_best_total():
    value = [[7, 5, 1, 0], [6, 1, 0, 0], [5, 4, 3, 1]]
    best = max(sum(value[r][c] for r, c in enumerate(cols)) for cols in permutations(range(4), 3))
    assert sum(value[r][c] for r, c in enumerate(assign(value))) == best == 14
    assert assign([[5.0], [9.0]]) == [None, 0]  # one player, two spots
    assert assign([[0.0]]) == [None]


def test_players_go_where_they_play():
    players = [(i, 50, pos, None) for i, (pos, *_) in enumerate(FORMATIONS["4-3-3"])]
    # A second striker who did more than every midfielder still doesn't play in midfield
    team, _ = line_up([*players, (99, 90, "ST", None), (98, 45, "CB", None)], FORMATIONS["4-3-3"])
    assert team == [0, 1, 2, 3, 4, 5, 6, 7, 8, 99, 10]
    assert fit("LW", "LM", None) > fit("LW", "ST", "LW") > fit("LW", "ST", None) > fit("LW", "CB", None)
    assert fit("GK", "ST", "GK") == fit("CB", "GK", None) == 0
    assert all(len(spots) == 11 for spots in FORMATIONS.values())


def test_hall_of_fame(api):  # noqa: F811
    db = api.app.dependency_overrides[get_db]()
    chelsea, psg = api.clubs["chelsea"], api.clubs["psg"]
    cid = chelsea.career_id

    def hall():
        return hall_of_fame(cid, db)

    got = hall()
    names = {pid: p["name"] for pid, p in got["people"].items()}
    nusa = next(pid for pid, name in names.items() if name == "Antonio Nusa")
    assert got["clubs"] == 2 and got["years"] == 2
    assert [(r["club"]["name"], names[r["player_id"]]) for r in got["legends"]] == [("Milan", "Veteran"), ("Chelsea", "Antonio Nusa")]
    assert {r["key"]: (names[r["player_id"]], r["value"]) for r in got["totals"]}["goals"] == ("Antonio Nusa", 12)
    assert [(r["key"], r["season_label"]) for r in got["single_seasons"]][0] == ("goals", "2027/28")
    assert got["signing"]["fee"] == 56e6 and got["results"] is None
    # No numbers for Milan, where Veteran counts for being there, with the cup won that season
    assert [s["club"] for s in got["without_stats"]] == ["Milan", "Milan"]
    veteran = next(p for p in got["people"].values() if p["name"] == "Veteran")
    assert veteran["goals"] is None and [(t["name"], t["count"]) for t in veteran["trophies"]] == [("Coppa Italia", 1)]
    # Left before 1 November, and someone else's player
    assert not {"Left Out", "Kid"} & set(names.values())

    db.add_all([PlayerRating(player_id=nusa, date=20270801, overall=86), PlayerRating(player_id=nusa, date=20280101, overall=91)])
    db.commit()
    climb = next(r for r in hall()["single_seasons"] if r["key"] == "growth")
    assert (climb["value"], climb["from"], climb["to"]) == (5, 86, 91)


def test_biggest_matches_need_a_whole_season_of_results(api):  # noqa: F811
    db = api.app.dependency_overrides[get_db]()
    milan, psg = api.clubs["milan"], api.clubs["psg"]
    season = db.query(Season).filter(Season.year == 2026).one()
    cup = db.query(Competition).first()
    scores = [(1, 0), (5, 1), (2, 2), (0, 3), (4, 4), (1, 0), (1, 0), (1, 0), (0, 0), (0, 1)]
    for i, (mine, theirs) in enumerate(scores):
        home = i % 2 == 0
        db.add(CompetitionFixture(
            career_id=milan.career_id, season_id=season.id, competition_id=cup.id, comp_obj_id=1, stage_id=1, stage="Round",
            date=20260901 + i, home_club_id=(milan if home else psg).id, away_club_id=(psg if home else milan).id,
            home_goals=mine if home else theirs, away_goals=theirs if home else mine, status="FT"))
    db.commit()
    got = hall_of_fame(milan.career_id, db)["results"]
    assert {m["key"]: (m["match"]["home_goals"], m["match"]["away_goals"]) for m in got["matches"]} == {
        "win": (1, 5), "loss": (3, 0), "goals": (4, 4)}
    assert (got["winning"]["length"], got["unbeaten"]["length"]) == (3, 5)
    assert (got["unbeaten"]["from"], got["unbeaten"]["to"]) == (20260905, 20260909)


def test_a_career_without_matches_has_an_empty_hall(api):  # noqa: F811
    db = api.app.dependency_overrides[get_db]()
    db.query(ManagerSeasonHistory).update({"matches": 0})
    db.commit()
    got = hall_of_fame(api.clubs["milan"].career_id, db)
    assert got["star"] is None and got["people"] == {} and got["legends"] == [] and got["seasons"] == []
