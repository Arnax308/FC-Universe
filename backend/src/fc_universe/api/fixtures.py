"""Fixtures, results and tables: any competition, any season, and each club's European story."""

from collections import defaultdict

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from fc_universe.api.common import can_rename, club_brief, resolve_trophy_icon, season_label, user_club
from fc_universe.database import get_db
from fc_universe.models import (
    Career, Club, Competition, CompetitionFixture, CompetitionTableRow, Season, TimelineEvent,
)
from fc_universe.services.fixtures import EUROPE, campaign_verdict, club_campaigns, winner
from fc_universe.services.honours import forget

router = APIRouter(tags=["fixtures"])

ORDER = {"continental": 0, "cup": 1, "league": 2}
TOP_LEAGUES = {13: 0, 53: 1, 19: 2, 31: 3, 16: 4}
EUROPE_ORDER = {name: i for i, name in enumerate(EUROPE.values())}


def _clubs(db: Session, ids: set[int]) -> dict[int, dict]:
    return {c.id: club_brief(c) for c in db.query(Club).filter(Club.id.in_(ids))}


def fixture_dict(f: CompetitionFixture, clubs: dict[int, dict], **extra) -> dict:
    return {
        "id": f.id, "date": f"{f.date // 10000}-{f.date // 100 % 100:02d}-{f.date % 100:02d}",
        "time": f"{f.time // 100:02d}:{f.time % 100:02d}" if f.time is not None else None,
        "stage": f.stage, "stage_id": f.stage_id, "group": f.group, "matchday": f.matchday,
        "home": clubs.get(f.home_club_id), "away": clubs.get(f.away_club_id),
        "home_goals": f.home_goals, "away_goals": f.away_goals,
        "home_pens": f.home_pens, "away_pens": f.away_pens, "status": f.status, "winner": winner(f), **extra,
    }


def _season(db: Session, career_id: int, years: list[int], wanted: int | None) -> tuple[int, int]:
    year = wanted if wanted in years else years[0]
    return year, db.query(Season.id).filter(Season.career_id == career_id, Season.year == year).scalar()


@router.get("/careers/{career_id}/competitions")
def competitions(career_id: int, season: int | None = None, db: Session = Depends(get_db)):
    """Competitions with fixtures on file for a season; ``mine`` marks those the user's club is in."""
    years = sorted({y for (y,) in db.query(Season.year).join(
        CompetitionFixture, CompetitionFixture.season_id == Season.id).filter(Season.career_id == career_id)}, reverse=True)
    if not years:
        return {"seasons": [], "season": None, "competitions": []}
    season, season_id = _season(db, career_id, years, season)
    mine = user_club(db, db.get(Career, career_id))
    fixture = CompetitionFixture
    listed = db.query(fixture.comp_obj_id, Competition).join(Competition, Competition.id == fixture.competition_id).filter(
        fixture.career_id == career_id, fixture.season_id == season_id).distinct().all()
    in_it = {c for (c,) in db.query(fixture.comp_obj_id).filter(
        fixture.career_id == career_id, fixture.season_id == season_id,
        (fixture.home_club_id == mine.id) | (fixture.away_club_id == mine.id)).distinct()} if mine else set()
    out = [{"id": obj, "name": c.name, "type": c.type, "icon": resolve_trophy_icon(c.name), "mine": obj in in_it,
            "_sort": (ORDER.get(c.type, 3), EUROPE_ORDER.get(c.name, 9), TOP_LEAGUES.get(c.game_id, 9), c.name)}
           for obj, c in listed]
    out.sort(key=lambda c: c.pop("_sort"))
    return {"seasons": years, "season": season, "season_label": season_label(season), "competitions": out,
            "my_club_id": mine.id if mine else None}


@router.get("/careers/{career_id}/competitions/{comp_obj_id}/fixtures")
def competition_season(career_id: int, comp_obj_id: int, season: int, db: Session = Depends(get_db)):
    """A competition's season, stage by stage: tables where there are any, and every match."""
    season_id = db.query(Season.id).filter(Season.career_id == career_id, Season.year == season).scalar()
    where = lambda m: (m.career_id == career_id, m.season_id == season_id, m.comp_obj_id == comp_obj_id)  # noqa: E731
    fixtures = db.query(CompetitionFixture).filter(*where(CompetitionFixture)).order_by(
        CompetitionFixture.date, CompetitionFixture.time, CompetitionFixture.id).all()
    if not fixtures:
        raise HTTPException(status_code=404, detail="No fixtures on file for that competition and season")
    rows = db.query(CompetitionTableRow).filter(*where(CompetitionTableRow)).order_by(CompetitionTableRow.position).all()
    clubs = _clubs(db, {f.home_club_id for f in fixtures} | {f.away_club_id for f in fixtures} | {r.club_id for r in rows})
    comp = db.get(Competition, fixtures[0].competition_id)
    stages = {}
    for f in fixtures:
        s = stages.setdefault(f.stage_id, {"id": f.stage_id, "label": f.stage, "tables": {}, "fixtures": []})
        s["fixtures"].append(fixture_dict(f, clubs))
    for r in rows:
        if r.stage_id in stages:
            stages[r.stage_id]["tables"].setdefault(r.group, []).append({
                "position": r.position, "club": clubs.get(r.club_id), "played": r.wins + r.draws + r.losses,
                "wins": r.wins, "draws": r.draws, "losses": r.losses, "goals_for": r.goals_for,
                "goals_against": r.goals_against, "points": r.points})
    ordered = [stages[k] for k in sorted(stages)]
    for s in ordered:
        s["tables"] = [{"group": g, "rows": t} for g, t in sorted(s["tables"].items(), key=lambda kv: kv[0] or "")]
        s["played"] = sum(f["status"] is not None for f in s["fixtures"])
    return {"id": comp_obj_id, "name": comp.name, "type": comp.type, "season": season,
            "season_label": season_label(season), "stages": ordered}


@router.get("/careers/{career_id}/clubs/{club_id}/fixtures")
def club_fixtures(career_id: int, club_id: int, season: int | None = None, db: Session = Depends(get_db)):
    """A club's matches in a season, plus its record in Europe for every season on file."""
    club = db.query(Club).filter(Club.career_id == career_id, Club.id == club_id).first()
    if not club:
        raise HTTPException(status_code=404, detail="Club not found")
    f = CompetitionFixture
    ours = (f.career_id == career_id, (f.home_club_id == club_id) | (f.away_club_id == club_id))
    years = sorted({y for (y,) in db.query(Season.year).join(f, f.season_id == Season.id).filter(*ours)}, reverse=True)
    names = {c.id: c for c in db.query(Competition).filter(Competition.career_id == career_id)}
    europe_ids = {i for i, c in names.items() if c.name in EUROPE_ORDER}
    titles = {(e.related_competition_id, y) for e, y in db.query(TimelineEvent, Season.year).join(
        Season, Season.id == TimelineEvent.season_id).filter(
        TimelineEvent.career_id == career_id, TimelineEvent.related_club_id == club_id,
        TimelineEvent.event_type.in_(("trophy", "honour")))}

    campaigns = club_campaigns(db, career_id, club_id, europe_ids) if europe_ids else []
    matches = []
    if years:
        season, season_id = _season(db, career_id, years, season)
        matches = db.query(f).filter(*ours, f.season_id == season_id).order_by(f.date, f.time).all()
    seen = [m for c in campaigns for m in c["fixtures"]] + matches
    clubs = _clubs(db, {m.home_club_id for m in seen} | {m.away_club_id for m in seen})
    on_file = {(c["season_year"], c["competition_id"]) for c in campaigns}
    row = CompetitionTableRow
    positions = {}  # (year, competition) -> (position, teams), latest stage last
    for year, comp_id, comp_obj, season_id_, stage_id, position in (
        db.query(Season.year, row.competition_id, row.comp_obj_id, row.season_id, row.stage_id, row.position)
        .join(Season, Season.id == row.season_id)
        .filter(row.career_id == career_id, row.club_id == club_id, row.competition_id.in_(europe_ids))
        .order_by(row.stage_id)
    ):
        teams = db.query(row.id).filter(row.career_id == career_id, row.season_id == season_id_,
                                        row.comp_obj_id == comp_obj, row.stage_id == stage_id).count()
        positions[(year, comp_id)] = (position, teams)
    verdicts = {
        (c["season_year"], c["competition_id"]): campaign_verdict(
            c["fixtures"], club_id, positions.get((c["season_year"], c["competition_id"])),
            (c["competition_id"], c["season_year"]) in titles) for c in campaigns}
    europe = [{
        "season_year": c["season_year"], "season_label": season_label(c["season_year"]),
        "competition": names[c["competition_id"]].name, "icon": resolve_trophy_icon(names[c["competition_id"]].name),
        **{k: c[k] for k in ("played", "wins", "draws", "losses", "goals_for", "goals_against")},
        "champion": verdicts[(c["season_year"], c["competition_id"])][1] == "won",
        "verdict": verdicts[(c["season_year"], c["competition_id"])][0],
        "state": verdicts[(c["season_year"], c["competition_id"])][1],
        "fixtures": [fixture_dict(m, clubs) for m in c["fixtures"]],
    } for c in campaigns]
    # Titles from seasons whose matches were never synced still belong in the story
    europe += [{"season_year": y, "season_label": season_label(y), "competition": names[c].name,
                "icon": resolve_trophy_icon(names[c].name), "played": None, "champion": True, "state": "won",
                "verdict": "Winners", "fixtures": []}
               for c, y in titles if c in europe_ids and (y, c) not in on_file]
    europe.sort(key=lambda e: (-e["season_year"], EUROPE_ORDER[e["competition"]]))
    totals = defaultdict(int)
    for e in europe:
        for k in ("played", "wins", "draws", "losses", "goals_for", "goals_against"):
            totals[k] += e.get(k) or 0
        totals["titles"] += e["champion"]
    return {
        "seasons": years, "season": season if years else None, "season_label": season_label(season) if years else None,
        "fixtures": [fixture_dict(m, clubs, competition=names[m.competition_id].name) for m in matches],
        "europe": europe, "europe_totals": dict(totals),
    }


@router.post("/careers/{career_id}/competitions/{competition_id}/rename")
def rename_competition(career_id: int, competition_id: int, name: str, db: Session = Depends(get_db)):
    """Name a competition the save has no name for. Later syncs keep it."""
    comp = db.query(Competition).filter(Competition.career_id == career_id, Competition.id == competition_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Competition not found")
    name = " ".join(name.split())[:80]
    if not name:
        raise HTTPException(status_code=400, detail="Give the competition a name")
    if not can_rename(comp):
        raise HTTPException(status_code=409, detail=f"{comp.name} already has its own name")
    for e in db.query(TimelineEvent).filter(TimelineEvent.related_competition_id == comp.id):
        e.description = e.description.replace(comp.name, name)
    comp.name, comp.is_renamed = name, True
    db.commit()
    forget(career_id)
    return {"success": True, "data": {"id": comp.id, "name": comp.name}}
