from types import SimpleNamespace as NS

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from fc_universe.api import clubs, fixtures, players, scouting
from fc_universe.database import Base, get_db
from fc_universe.models import (
    Career, Club, Competition, CompetitionFixture, Player, PlayerCompetitionStats, PlayerMove, PlayerSeasonStats, Season,
    ShortlistEntry, TimelineEvent, Transfer,
)
from fc_universe.services import honours, import_service, moves, shortlist
from fc_universe.services.career_admin import delete_career
from fc_universe.services.nations import nation_for
from fc_universe.services.roles import pack_roles, unpack_roles
from fc_universe.services.trophies import trophy_title

REAL = {"strings": ["Paris Saint-Germain", "UEFA Champions League", "Individual", "Ballon d'Or", "FC Old", "France",
                    "FIFA World Cup", "UEFA Super Cup"],
        "players": {"231443": [1997, [[0, 1, [-2024, -2027]], [2, 3, [2025]], [5, 6, [2018]], [0, 7, [2025, 2026]]],
                               [[2015, 2016, 4, 0], [2016, 2023, 4, 0], [2023, None, 0, 0]]]}}


@pytest.fixture
def world(monkeypatch):
    """FC 27 career in its third season. PSG won the title in 2027/28 and a modded cup in 2028/29."""
    monkeypatch.setattr(honours, "real_data", lambda: REAL)
    for module in (scouting, moves):
        monkeypatch.setattr(module, "real_data", lambda: REAL)
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    career = Career(name="Story", save_identifier="fc27:x", game_version="FC 27")
    db.add(career)
    db.flush()
    cid = career.id
    seasons = {y: Season(career_id=cid, year=y, is_current=y == 2029) for y in (2026, 2027, 2028, 2029)}
    league = Competition(career_id=cid, game_id=16, name="France Ligue 1", type="league")
    modded = Competition(career_id=cid, game_id=100268, name="Competition 268", type="cup")
    psg = Club(career_id=cid, game_id=73, name="Paris Saint-Germain", league="France Ligue 1", overall_rating=88)
    city = Club(career_id=cid, game_id=10, name="Manchester City", league="England Premier League", overall_rating=87)
    db.add_all([*seasons.values(), league, modded, psg, city])
    db.flush()
    star = Player(career_id=cid, game_id=231443, known_name="Ousmane Dembélé", birth_year=1997, overall=89, potential=93,
                  position="ST", secondary_positions="RW, CAM", nationality="France", nation_code="fr", gender=0,
                  current_club_id=city.id, previous_club_id=psg.id, joined_on=20290801, roles=",136,41,")
    kid = Player(career_id=cid, game_id=400001, known_name="João Pedro Lima", birth_year=2011, overall=62, potential=90,
                 position="RW", nationality="Brazil", nation_code="br", gender=0, current_club_id=psg.id,
                 joined_on=20280102, roles=",36,")
    db.add_all([star, kid])
    db.flush()
    for season, comp in ((2027, league), (2028, modded)):
        db.add(TimelineEvent(career_id=cid, season_id=seasons[season].id, event_type="honour", related_club_id=psg.id,
                             related_competition_id=comp.id, description=f"PSG have won the {comp.name}!"))
    db.commit()
    honours.forget(cid)
    app = FastAPI()
    for module in (scouting, players, fixtures, clubs):
        app.include_router(module.router)
    app.dependency_overrides[get_db] = lambda: db
    yield NS(db=db, api=TestClient(app), cid=cid, career=career, star=star, kid=kid, psg=psg, city=city,
             modded=modded, seasons=seasons)
    db.close()


def names(world, **query):
    body = world.api.get(f"/careers/{world.cid}/scout", params=query).json()
    return [p["known_name"] for p in body["players"]]


def test_filters_widen_within_a_kind_and_narrow_across_kinds(world):
    star, kid = world.star.known_name, world.kid.known_name
    assert names(world) == [star, kid]
    assert names(world, nation=["Brazil", "France"]) == [star, kid]
    assert names(world, nation=["Brazil", "France"], age_max=21) == [kid]
    assert names(world, position="RW") == [star, kid]  # a second position counts
    assert names(world, role=36) == [star, kid]        # Role+ or better
    assert names(world, role=136) == [star]            # Role++ only
    assert names(world, league="France Ligue 1", club=world.city.id) == [star, kid]
    assert names(world, league="France Ligue 1", overall_min=70) == []
    assert names(world, sort="growth") == [kid, star]


def test_names_need_no_accents_and_forgive_typos(world):
    assert names(world, q="dembele") == ["Ousmane Dembélé"]
    assert names(world, q="lima joao") == ["João Pedro Lima"]
    body = world.api.get(f"/careers/{world.cid}/scout", params={"q": "ousmane dembelle"}).json()
    assert body["corrected"] == "ousmane dembele" and body["total"] == 1


def test_trophies_come_from_real_life_and_the_career(world):
    assert names(world, trophy="Ballon d'Or") == ["Ousmane Dembélé"]
    assert names(world, trophy=["Ballon d'Or", "UEFA Champions League"]) == ["Ousmane Dembélé"]
    assert names(world, trophy="Ligue 1") == ["João Pedro Lima"]  # the star's 2027/28 club is unknown
    assert names(world, trophy="Competition 268") == ["Ousmane Dembélé", "João Pedro Lima"]


def test_suggestions_know_nicknames(world):
    def first(q):
        s = world.api.get(f"/careers/{world.cid}/suggest", params={"q": q}).json()["suggestions"]
        return (s[0]["type"], s[0]["label"]) if s else None

    assert first("demb") == ("player", "Ousmane Dembélé")
    assert first("ucl") == ("trophy", "UEFA Champions League")
    assert first("man city") == ("club", "Manchester City")
    assert first("fran") == ("nation", "France")
    assert first("premier") == ("league", "England Premier League")
    assert first("false 9++") == ("role", "False 9++")
    assert first("dembelle") == ("player", "Ousmane Dembélé")
    assert first("zzzzzz") is None and first("  ") is None


def test_one_cabinet_per_club_and_country(world):
    body = world.api.get(f"/careers/{world.cid}/players/{world.star.id}/profile").json()
    shelves = {c["name"]: {t["name"]: [(s["label"], s["real"]) for s in t["seasons"]] for t in c["trophies"]}
               for c in body["cabinets"]}
    assert shelves == {
        # real life stops where the career starts: no 2027/28 title and no autumn 2026 Super Cup
        "Paris Saint-Germain": {"UEFA Champions League": [("2024/25", True)], "UEFA Super Cup": [("2025", True)],
                                "Competition 268": [("2028/29", False)]},
        "France": {"FIFA World Cup": [("2018", True)]},
        "Individual awards": {"Ballon d'Or": [("2025", True)]},
    }
    assert [(t["from_club_name"], t["to_club_name"], t["date"] or t["year"], t["real"]) for t in body["transfers"]] == [
        ("Paris Saint-Germain", "Manchester City", "2029-08-01", False),
        ("FC Old", "Paris Saint-Germain", 2023, True), (None, "FC Old", 2015, True)]
    assert [r["name"] + r["level"] for r in body["roles"]] == ["Inside Forward++", "Advanced Forward+"]


def test_kept_moves_vouch_for_titles_and_carry_fees(world):
    db, star = world.db, world.star
    db.add(PlayerMove(career_id=world.cid, player_id=star.id, to_club_id=world.psg.id, joined_on=20230801, left_on=20290801))
    db.add(Transfer(career_id=world.cid, player_id=star.id, season_id=world.seasons[2029].id, from_club_id=world.psg.id,
                    to_club_id=world.city.id, fee=50_000_000, type="buy"))
    db.commit()
    honours.forget(world.cid)
    body = world.api.get(f"/careers/{world.cid}/players/{star.id}/profile").json()
    psg = next(c for c in body["cabinets"] if c["name"] == "Paris Saint-Germain")
    assert "Ligue 1" in [t["name"] for t in psg["trophies"]]
    assert [t["fee"] for t in body["transfers"]] == [50_000_000, None, None]
    delete_career(db, world.career)
    db.commit()
    assert db.query(PlayerMove).count() == 0


def test_a_real_move_in_the_first_summer_needs_the_save_to_agree(world, monkeypatch):
    spells = [[2023, 2026, 4, 0], [2026, None, 0, 0]]  # FC Old, then PSG in the summer FC 27 starts
    real = REAL | {"players": {"231443": [1997, [], spells]}}
    for module in (honours, moves):
        monkeypatch.setattr(module, "real_data", lambda: real)
    path = lambda: [(m["year"], m["to_club_name"], m["real"])  # noqa: E731
                    for m in world.api.get(f"/careers/{world.cid}/players/{world.star.id}/profile").json()["transfers"]]
    assert path() == [(2029, "Manchester City", False), (2026, "Paris Saint-Germain", True), (2023, "FC Old", True)]
    world.star.previous_club_id = None
    world.db.commit()
    assert path() == [(2029, "Manchester City", False), (2023, "FC Old", True)]


def test_a_title_belongs_to_whoever_was_there_that_day(world):
    """City win the super cup in August and sell one player and sign another in January."""
    w = world
    super_cup = Competition(career_id=w.cid, game_id=132, name="UEFA Super Cup", type="continental")
    league_cup = Competition(career_id=w.cid, game_id=630, name="EFL Cup", type="cup")
    w.db.add_all([super_cup, league_cup])
    w.db.flush()
    season = w.seasons[2029]

    def player(game_id, name, club, before, joined):
        p = Player(career_id=w.cid, game_id=game_id, known_name=name, birth_year=2001, overall=85, gender=0,
                   current_club_id=club.id, previous_club_id=before.id, joined_on=joined)
        w.db.add(p)
        w.db.flush()
        w.db.add(PlayerSeasonStats(player_id=p.id, season_id=season.id, club_id=club.id))
        return p

    signed = player(1, "January signing", w.city, w.psg, 20300109)
    sold = player(2, "January sale", w.psg, w.city, 20300109)
    w.db.add(PlayerSeasonStats(player_id=w.star.id, season_id=season.id, club_id=w.city.id))  # there since 1 August
    for comp in (super_cup, league_cup):
        w.db.add(TimelineEvent(career_id=w.cid, season_id=season.id, event_type="honour", related_club_id=w.city.id,
                               related_competition_id=comp.id, description="City win"))
    w.db.add(CompetitionFixture(
        career_id=w.cid, season_id=season.id, competition_id=league_cup.id, comp_obj_id=627, stage_id=1, stage="Final",
        group="", matchday=1, date=20300321, time=1500, home_club_id=w.city.id, away_club_id=w.psg.id, home_goals=1,
        away_goals=0, status="FT"))
    w.db.commit()

    def won(p):
        return sorted(h.title for h in honours.CareerHonours(w.db, w.career).players.get(p.id, []) if h.club_id == w.city.id)

    assert won(w.star) == ["EFL Cup", "UEFA Super Cup"]
    assert won(signed) == ["EFL Cup"]
    assert won(sold) == ["UEFA Super Cup"]


def test_symbols_alone_suggest_nothing(world):
    assert world.api.get(f"/careers/{world.cid}/suggest", params={"q": "+"}).json()["suggestions"] == []


def test_unnamed_trophies_can_be_named_and_keep_it(world):
    url = f"/careers/{world.cid}/competitions/{world.modded.id}/rename"
    assert world.api.post(url, params={"name": "   "}).status_code == 400
    assert world.api.post(url, params={"name": " Turkish  Cup "}).json()["data"]["name"] == "Turkish Cup"
    assert names(world, trophy="Turkish Cup") == ["Ousmane Dembélé", "João Pedro Lima"]
    assert world.db.query(TimelineEvent).filter(TimelineEvent.description.contains("Turkish Cup")).count() == 1
    # a later sync asks for the same competition under its number
    writer = import_service.ImportService(world.db)
    writer.career, writer.comps = world.career, {c.game_id: c for c in world.db.query(Competition)}
    assert writer._synthetic_comp(268, "Competition 268", "cup").name == "Turkish Cup"
    league = world.db.query(Competition).filter(Competition.game_id == 16).one()
    assert world.api.post(f"/careers/{world.cid}/competitions/{league.id}/rename", params={"name": "x"}).status_code == 409


def test_a_sync_keeps_the_spell_the_save_forgets(world):
    importer = import_service.ImportService(world.db)
    importer.career, importer._event_keys = world.career, set()
    clubs = {73: world.psg, 10: world.city}
    raw = {"CZUM": [{"ykFq": 231443, "vTpl": 164000, "FYhg": 136, "enmm": 18}],
           "RrqT": [{"ykFq": 231443, "mCXg": 73}], "rIsB": [{"ykFq": 231443, "wDHM": 10}]}
    by_id = {world.psg.id: 73, world.city.id: 10}
    for _ in range(2):  # a second sync of the same save adds nothing
        importer._import_players(raw, clubs, by_id, world.seasons[2029], False)
        world.db.commit()
    kept = world.db.query(PlayerMove).all()
    assert [(m.to_club_id, m.from_club_id, m.joined_on) for m in kept] == [(world.city.id, world.psg.id, 20290801)]
    star = world.star
    assert (star.current_club_id, star.previous_club_id, star.joined_on) == (
        world.psg.id, world.city.id, import_service.ea_date(164000))
    assert star.known_name == "Ousmane Dembélé" and star.roles == ",136,"


def test_club_story_has_records_and_the_derby(world):
    db, psg, city, star, kid = world.db, world.psg, world.city, world.star, world.kid
    url = f"/careers/{world.cid}/clubs/{psg.id}/story"
    empty = world.api.get(url).json()
    assert empty["rivalry"] is None and "goals" not in empty["records"]
    psg.rival_team_id = city.game_id
    for year, player, goals, apps in ((2027, star, 20, 30), (2028, star, 11, 25), (2028, kid, 31, 38)):
        db.add(PlayerCompetitionStats(career_id=world.cid, player_id=player.id, season_id=world.seasons[year].id,
                                      comp_obj_id=1, club_id=psg.id, goals=goals, appearances=apps))
    league = db.query(Competition).filter(Competition.game_id == 16).one()
    for i, (home, away, score, status) in enumerate((
            (psg, city, (2, 0), "FT"), (city, psg, (1, 1), "PEN"), (city, psg, (3, 1), "FT"), (psg, city, (None, None), None))):
        db.add(CompetitionFixture(career_id=world.cid, season_id=world.seasons[2028].id, competition_id=league.id,
                                  comp_obj_id=1, stage_id=i, stage="League", date=20280901 + i, home_club_id=home.id,
                                  away_club_id=away.id, home_goals=score[0], away_goals=score[1], status=status,
                                  home_pens=4 if status == "PEN" else None, away_pens=5 if status == "PEN" else None))
    db.add(Transfer(career_id=world.cid, player_id=star.id, from_club_id=psg.id, to_club_id=city.id, fee=9e7, type="buy"))
    db.commit()
    story = world.api.get(url).json()
    assert story["since"] == "2027/28"
    totals = {k: (r["player"]["name"], r["value"]) for k, r in story["records"].items()}
    assert totals["goals"] == ("Ousmane Dembélé", 31)  # level on goals: he played more
    assert totals["appearances"] == ("Ousmane Dembélé", 55) and totals["sale"] == ("Ousmane Dembélé", 9e7)
    assert story["records"]["goals"]["still_here"] is False
    assert story["records"]["trophies"]["value"] == 2  # real-life titles stay out of the career's book
    derby = story["rivalry"]
    assert derby["rival"]["name"] == "Manchester City" and derby["trophies"] == [2, 0]
    assert derby["record"] == dict(played=3, wins=1, draws=1, losses=1, goals_for=4, goals_against=4)
    assert [m["date"] for m in derby["meetings"]] == ["2028-09-03", "2028-09-02", "2028-09-01"]
    assert derby["next"]["date"] == "2028-09-04"


def test_shortlist_keeps_what_changed(world):
    db, kid, url = world.db, world.kid, f"/careers/{world.cid}/shortlist"
    world.career.game_date = 20290901
    db.commit()
    for _ in range(2):  # starring twice is starring once
        assert world.api.post(f"{url}/{kid.id}").status_code == 200
    assert world.api.post(f"{url}/99999").status_code == 404
    shortlist.record_changes(db, world.career)  # nothing changed yet
    kid.overall, kid.current_club_id, world.career.game_date = 66, world.city.id, 20300115
    db.add(TimelineEvent(career_id=world.cid, season_id=world.seasons[2028].id, event_type="honour",
                         related_club_id=world.psg.id, related_competition_id=world.modded.id, description="again"))
    shortlist.record_changes(db, world.career)
    db.commit()
    card, = world.api.get(url).json()["players"]
    assert (card["overall_change"], card["potential_change"], card["since"]) == (4, 0, 20290901)
    assert [(h["date"], h["overall"], h["club"]["name"]) for h in card["history"]] == [
        (20290901, 62, "Paris Saint-Germain"), (20300115, 66, "Manchester City")]
    assert world.api.get(f"/careers/{world.cid}/scout", params={"q": "lima"}).json()["players"][0]["shortlisted"]
    assert world.api.delete(f"{url}/{kid.id}").status_code == 200
    assert world.api.get(url).json()["players"] == []
    world.api.post(f"{url}/{kid.id}")  # starred again before the next sync: nothing is lost
    assert len(world.api.get(url).json()["players"][0]["history"]) == 2
    world.api.delete(f"{url}/{kid.id}")
    shortlist.record_changes(db, world.career)
    assert db.query(ShortlistEntry).count() == 0
    world.api.post(f"{url}/{kid.id}")
    assert world.api.get(url).json()["players"][0]["overall_change"] == 0
    delete_career(db, world.career)
    assert db.query(ShortlistEntry).count() == 0


def test_roles_nations_and_titles():
    assert pack_roles({"FYhg": 141, "ERce": 43, "HSMQ": 0}) == ",141,43,"
    assert pack_roles({}) is None and unpack_roles(None) == []
    assert [(r["position"], r["name"], r["level"]) for r in unpack_roles(",43,141,")] == [
        ("ST", "Advanced Forward", "++"), ("ST", "False 9", "+")]
    assert [nation_for(i)[0] for i in (15, 108, 117, 129, 133, 167, 195, 208)] == [
        "Montenegro", "Ivory Coast", "Ghana", "Morocco", "Nigeria", "South Korea", "Australia", "Estonia"]
    assert trophy_title("UEFA EURO") == trophy_title("UEFA European Championship")
    assert trophy_title("Mod Cup 9000") == "Mod Cup 9000"
