"""The story of a career: the transfer center, each season at each club, and the timeline."""

from collections import defaultdict

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from fc_universe.api.career_profile import get_career_profile
from fc_universe.api.common import club_brief, resolve_trophy_icon, season_label, trophy_dict, trophy_rows
from fc_universe.api.fixtures import EUROPE_ORDER, ORDER, TOP_LEAGUES
from fc_universe.api.stats import _cached_awards, club_seasons, league_tables, player_brief
from fc_universe.api.remember import remembered
from fc_universe.database import get_db
from fc_universe.models import (
    Career, Club, ClubSeasonStats, Competition, Player, PlayerCompetitionStats, PlayerMove, Season, ShortlistEntry,
    TimelineEvent,
)
from fc_universe.services.deals import SORTS, Deal, career_deals, managed_clubs
from fc_universe.services.fixtures import campaign_verdict, club_campaigns
from fc_universe.services.growth import best_riser
from fc_universe.services.honours import club_spells
from fc_universe.services.trophies import fold

router = APIRouter(tags=["story"])

BIG_CUPS = ("FA Cup", "Copa del Rey", "DFB-Pokal", "Coppa Italia", "Coupe de France", "EFL Cup (Carabao)")
LEGENDS = ("goals", "assists", "appearances")


def _career(db: Session, career_id: int) -> Career:
    career = db.get(Career, career_id)
    if not career:
        raise HTTPException(status_code=404, detail="Career not found")
    return career


def _starred(db: Session, career_id: int) -> set[int]:
    return {pid for (pid,) in db.query(ShortlistEntry.player_id).filter(
        ShortlistEntry.career_id == career_id, ShortlistEntry.is_active)}


def _fame(comp: Competition) -> tuple:
    """Sorts World Cups before European cups, the top leagues, their cups and everything else."""
    if comp.type in ("international", "continental"):
        return comp.type == "continental", EUROPE_ORDER.get(comp.name, 9), comp.name
    if comp.game_id in TOP_LEAGUES:
        return 2, TOP_LEAGUES[comp.game_id], comp.name
    return (3, BIG_CUPS.index(comp.name), comp.name) if comp.name in BIG_CUPS else (4, 0, comp.name)


def _iso(date: int | None) -> str | None:
    return f"{date // 10000}-{date // 100 % 100:02d}-{date % 100:02d}" if date else None


def _deal_rows(db: Session, career: Career, deals: list[Deal], mine: dict[int, list[int]], starred: set[int]) -> list[dict]:
    players = {p.id: p for p in db.query(Player).filter(Player.id.in_({d.player_id for d in deals if d.player_id}))}
    clubs = {c.id: club_brief(c) for c in db.query(Club).filter(
        Club.id.in_({c for d in deals for c in (d.from_id, d.to_id) if c}))}
    today = (career.game_date or 0) // 10000
    out = []
    for d in deals:
        p, ours = players.get(d.player_id), mine.get(d.year, ())
        out.append({
            "id": f"{d.player_id or d.name}-{d.from_id}-{d.to_id}-{d.date or d.year}", "name": d.name,
            "player": {**player_brief(p), "potential": p.potential,
                       "age": today - p.birth_year if today and p.birth_year else None} if p else None,
            "from_club": clubs.get(d.from_id), "to_club": clubs.get(d.to_id), "fee": d.fee, "type": d.type,
            "date": _iso(d.date), "season_year": d.year, "season_label": season_label(d.year),
            "starred": d.player_id in starred,
            "mine": "in" if d.to_id in ours else "out" if d.from_id in ours else None,
        })
    return out


@router.get("/careers/{career_id}/deals")
def transfer_center(career_id: int, season: int | None = None, mine: bool = False, type: str | None = None,
                    gender: int | None = None, club_id: int | None = None, q: str | None = None, sort: str = "fee",
                    limit: int = 40, db: Session = Depends(get_db)):
    """Transfers on file, sorted and filtered. The latest deal of every shortlisted player comes
    back separately, whatever the filters, so it can go on top."""
    career = _career(db, career_id)
    everything, managed, starred = career_deals(db, career), managed_clubs(db, career), _starred(db, career_id)

    def ours(d):
        return d.to_id in managed.get(d.year, ()) or d.from_id in managed.get(d.year, ())

    found = [d for d in everything if (season is None or d.year == season) and (not type or d.type == type)
             and (gender is None or d.gender == gender) and (not mine or ours(d))
             and (club_id is None or club_id in (d.from_id, d.to_id))]
    if q and q.strip():
        want = fold(q)
        clubs = {cid for cid, name in db.query(Club.id, Club.name).filter(Club.career_id == career_id)
                 if want in fold(name or "")}
        found = [d for d in found if want in fold(d.name) or d.from_id in clubs or d.to_id in clubs]
    found.sort(key=SORTS.get(sort, SORTS["fee"]))

    latest = {}
    for d in sorted((d for d in everything if d.player_id in starred), key=lambda d: (d.year, d.date or 0)):
        latest[d.player_id] = d
    record = max((d for d in found if d.fee), key=lambda d: d.fee, default=None)
    page = found[:min(limit, 1000)]
    return {
        "total": len(found), "deals": _deal_rows(db, career, page, managed, starred),
        "shortlist": _deal_rows(db, career, sorted(latest.values(), key=SORTS["newest"]), managed, starred),
        "shortlisted": len(starred), "with_fee": sum(1 for d in found if d.fee),
        "record": _deal_rows(db, career, [record], managed, starred)[0] if record else None,
        "seasons": sorted({d.year for d in everything}, reverse=True),
    }


def _chapters(db: Session, career_id: int) -> list[dict]:
    """Every season at every club the user managed, newest first."""
    profile = get_career_profile(career_id, db)["data"]
    spells = [(t, s) for t in profile["club_journey"] for s in t["seasons"] if t["club"]]
    last = spells[-1] if spells else None
    spells = [(t, s) for t, s in spells if s["matches"] or (t, s) == last]
    per_year = defaultdict(list)
    for t, s in spells:
        per_year[s["year"]].append(t["club"]["id"])
    finals = {(club, year): (pos, name) for club, year, pos, name in db.query(
        ClubSeasonStats.club_id, Season.year, ClubSeasonStats.position, Competition.name)
        .join(Season, Season.id == ClubSeasonStats.season_id)
        .outerjoin(Competition, Competition.id == ClubSeasonStats.competition_id).filter(Season.career_id == career_id)}
    out = []
    for t, s in spells:
        club, year = t["club"], s["year"]
        order = per_year[year]
        part = order.index(club["id"])
        position, league = finals.get((club["id"], year), (None, None))
        out.append({
            "id": f"{year}-{club['id']}", "year": year, "season_label": s["season_label"], "club": club,
            **{k: s[k] for k in ("matches", "wins", "draws", "losses", "goals_for", "goals_against", "big_buy_player",
                                 "big_buy_amount", "big_sell_player", "big_sell_amount")},
            "position": s["table_position"] or position, "league": league or club["league"],
            "left_midseason": part < len(order) - 1, "joined_midseason": part > 0,
            "is_current": (t, s) == last, "trophies": [tr for tr in t["trophies"] if tr["year"] == year],
        })
    return out[::-1]


def _legends(db: Session, career: Career, chapters: list[dict]) -> dict:
    """Who stood out in all the user's seasons together: {"goals": {player, club, value}, ...}."""
    s = PlayerCompetitionStats
    spells = {(c["club"]["id"], c["year"]): c["club"] for c in chapters}
    rows = db.query(s.player_id, s.club_id, Season.year, *[func.sum(getattr(s, k)) for k in LEGENDS]).join(
        Season, Season.id == s.season_id).filter(
        s.career_id == career.id, s.club_id.in_({club for club, _ in spells})).group_by(s.player_id, s.club_id, Season.year)
    totals = defaultdict(lambda: [0] * len(LEGENDS))
    clubs = {}
    for pid, club, year, *numbers in rows:
        if (club, year) in spells:
            totals[pid] = [a + (b or 0) for a, b in zip(totals[pid], numbers)]
            clubs[pid] = spells[(club, year)]
    best = {}
    for i, stat in enumerate(LEGENDS):
        pid = max(totals, key=lambda p: totals[p][i], default=None)
        if pid and totals[pid][i]:
            best[stat] = (pid, totals[pid][i])
    players = {p.id: p for p in db.query(Player).filter(Player.id.in_({pid for pid, _ in best.values()}))}
    return {stat: {"player": player_brief(players[pid]), "club": clubs[pid], "value": int(v)} for stat, (pid, v) in best.items()}


@router.get("/careers/{career_id}/chapters")
def chapters(career_id: int, db: Session = Depends(get_db)):
    """The career as a list of seasons at clubs, with its standout players and biggest signing."""
    career = _career(db, career_id)
    listed, managed = _chapters(db, career_id), managed_clubs(db, career)
    bought = [d for d in career_deals(db, career) if d.fee and d.to_id in managed.get(d.year, ())]
    signing = max(bought, key=lambda d: d.fee, default=None)
    return {"manager_name": career.manager_name, "chapters": listed, "legends": _legends(db, career, listed),
            "signing": _deal_rows(db, career, [signing], managed, set())[0] if signing else None}


def _squad_then(db: Session, career: Career, club_id: int, year: int) -> list[dict]:
    """Players the save's join dates place at the club that season, for seasons with no stats on file."""
    first, last = year * 10000 + 701, (year + 1) * 10000 + 630
    moves = defaultdict(list)
    for m in db.query(PlayerMove).filter(PlayerMove.career_id == career.id):
        moves[m.player_id].append(m)
    here = {pid for pid, ms in moves.items() if any(m.to_club_id == club_id for m in ms)}
    players = db.query(Player).filter(Player.career_id == career.id, (
        (Player.current_club_id == club_id) | (Player.previous_club_id == club_id) | (Player.loan_from_id == club_id)
        | Player.id.in_(here)))
    there = [p for p in players if any(club == club_id and start <= last and end >= first
                                       for club, start, end in club_spells(p, moves[p.id]))]
    return [player_brief(p) for p in sorted(there, key=lambda p: -(p.overall or 0))]


@router.get("/careers/{career_id}/chapters/{year}/{club_id}")
def chapter(career_id: int, year: int, club_id: int, db: Session = Depends(get_db)):
    """One season at one club: squad numbers, table, cup runs, deals, awards and silverware."""
    career = _career(db, career_id)
    summary = next((c for c in _chapters(db, career_id) if c["year"] == year and c["club"]["id"] == club_id), None)
    if not summary:
        raise HTTPException(status_code=404, detail="You weren't at that club that season")
    season = next((s for s in club_seasons(career_id, club_id, db)["seasons"] if s["season_year"] == year), None)
    squad = season["squad"] if season else []

    league_id = (season and season["league"] or {}).get("competition_id")
    table = league_tables(career_id, year, league_id, db) if league_id else None
    if table and table["competition_id"] != league_id:
        table = None

    comps = {c.id: c for c in db.query(Competition).filter(Competition.career_id == career_id)}
    won = {(t["competition_id"]) for t in summary["trophies"]}
    runs = []
    for c in club_campaigns(db, career_id, club_id, {i for i, c in comps.items() if c.type != "league"}):
        if c["season_year"] != year or c["competition_id"] not in comps:
            continue
        comp = comps[c["competition_id"]]
        verdict, state = campaign_verdict(c["fixtures"], club_id, None, comp.id in won)
        runs.append({"name": comp.name, "icon": resolve_trophy_icon(comp.name), "verdict": verdict, "state": state,
                     **{k: c[k] for k in ("played", "wins", "draws", "losses", "goals_for", "goals_against")},
                     "_sort": (ORDER.get(comp.type, 3), EUROPE_ORDER.get(comp.name, 9), comp.name)})
    runs.sort(key=lambda r: r.pop("_sort"))

    deals = [d for d in career_deals(db, career) if d.year == year and club_id in (d.from_id, d.to_id)]
    deals.sort(key=SORTS["fee"])
    managed, starred = {year: [club_id]}, _starred(db, career_id)
    awards = [a for s in _cached_awards(db, career_id) if s["season_year"] == year for a in s["awards"]
              if a["club"] and a["club"]["id"] == club_id]
    climb = best_riser(db, career, [e["player"]["id"] for e in squad if e["player"]], year)
    return {
        **summary, "squad": squad, "squad_then": [] if squad else _squad_then(db, career, club_id, year),
        "table": table, "cup_runs": runs, "awards": awards,
        "riser": {"player": player_brief(db.get(Player, climb[0])), "from": climb[1], "to": climb[2]} if climb else None,
        "signings": _deal_rows(db, career, [d for d in deals if d.to_id == club_id], managed, starred),
        "departures": _deal_rows(db, career, [d for d in deals if d.from_id == club_id], managed, starred),
    }


@remembered(router.get("/careers/{career_id}/story"))
def story(career_id: int, gender: int = 0, db: Session = Depends(get_db)):
    """The timeline: for every season your own clubs first, then who won what, the biggest deals,
    the award winners, managers on the move and players who retired."""
    career = _career(db, career_id)
    managed, starred = managed_clubs(db, career), _starred(db, career_id)
    spells, champions, deals = defaultdict(list), defaultdict(list), defaultdict(list)
    for c in reversed(_chapters(db, career_id)):
        spells[c["year"]].append(c)
    for event, year, comp, club in trophy_rows(db, career_id):
        ours = bool(club) and club.id in managed.get(year, ())
        if not club or event.gender not in (gender, 2) or (event.event_type == "honour" and not ours):
            continue
        rank = (not ours, *(_fame(comp) if comp else (4, 0, "")))
        champions[year].append((rank, {**trophy_dict(event, year, comp, club), "mine": ours}))
    for d in career_deals(db, career):
        if d.gender == gender:
            deals[d.year].append(d)
    awards = {s["season_year"]: [a for a in s["awards"] if a["player"] and a["player"]["gender"] in (gender, None)]
              for s in _cached_awards(db, career_id)}

    dugout, farewells = defaultdict(list), defaultdict(list)
    for event, year, club, player in (
        db.query(TimelineEvent, Season.year, Club, Player)
        .join(Season, Season.id == TimelineEvent.season_id)
        .outerjoin(Club, Club.id == TimelineEvent.related_club_id)
        .outerjoin(Player, Player.id == TimelineEvent.related_player_id)
        .filter(TimelineEvent.career_id == career_id, TimelineEvent.gender.in_((gender, 2)),
                TimelineEvent.event_type.in_(("manager_move", "manager_appointment", "retirement")))
        .order_by(TimelineEvent.id.desc())
    ):
        if event.event_type == "retirement":
            farewells[year].append(player_brief(player) or {"name": event.description, "overall": None})
        else:
            prestige = (club.international_prestige or 0, club.overall_rating or 0) if club else (0, 0)
            dugout[year].append((prestige, {"text": event.description, "club": club_brief(club)}))

    years = sorted({y for (y,) in db.query(Season.year).filter(Season.career_id == career_id)}, reverse=True)
    out = []
    for year in years:
        ours = set(managed.get(year, ()))
        top = sorted(deals[year], key=SORTS["fee"])
        yours = [d for d in top if d.to_id in ours or d.from_id in ours]
        picked = yours[:6] + [d for d in top if d not in yours and (d.type == "buy" or d.fee)][:6]
        rows = _deal_rows(db, career, picked, managed, starred)
        listed = awards.get(year, [])
        leagues = {c["league"] for c in spells[year]}
        out.append({
            "year": year, "season_label": season_label(year), "spells": spells[year],
            "champions": [c for _, c in sorted(champions[year], key=lambda x: x[0])],
            "ballon_dor": next((a for a in listed if a["scope"] == "world"), None),
            "awards": [a for a in listed if a["scope"] == "club" or (a["scope"] == "league" and a["competition"] in leagues)],
            "your_deals": rows[:len(yours[:6])], "deals": rows[len(yours[:6]):], "deals_total": len(deals[year]),
            "dugout": [d for _, d in sorted(dugout[year], key=lambda x: x[0], reverse=True)],
            "farewells": sorted(farewells[year], key=lambda p: -(p["overall"] or 0)),
        })
    return {"current_year": next((s.year for s in db.query(Season).filter(
        Season.career_id == career_id, Season.is_current.is_(True))), None), "seasons": out}
