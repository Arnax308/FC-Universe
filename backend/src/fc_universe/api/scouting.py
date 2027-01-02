"""Scouting: find players by role, age, nationality, league, club, trophies or name."""

from collections import Counter

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from fc_universe.api.common import club_brief, current_season_year, resolve_trophy_icon, season_label
from fc_universe.api.remember import remembered
from fc_universe.database import get_db
from fc_universe.models import Career, Club, Player, ShortlistEntry
from fc_universe.services import shortlist
from fc_universe.parser.editions import edition_for
from fc_universe.services.honours import (
    ClubFinder, career_honours, competition_title_from_name, real_data, real_honours, real_year_counts, tally,
)
from fc_universe.services.kept import Kept
from fc_universe.services.roles import PLUS_PLUS, ROLES, unpack_roles
from fc_universe.services.search import CLUB_NICKNAMES, NICKNAMES, best, club_rows, player_names
from fc_universe.services.trophies import fold, trophy_title, trophy_weight

router = APIRouter(tags=["scouting"])

POSITIONS = {"GK": "Goalkeeper", "RB": "Right back", "CB": "Centre back", "LB": "Left back",
             "CDM": "Defensive midfielder", "CM": "Central midfielder", "CAM": "Attacking midfielder",
             "RM": "Right midfielder", "LM": "Left midfielder", "RW": "Right winger", "LW": "Left winger",
             "ST": "Striker"}
SORTS = {
    "overall": (Player.overall.desc(), Player.potential.desc()),
    "potential": (Player.potential.desc(), Player.overall.desc()),
    "growth": ((Player.potential - Player.overall).desc(), Player.potential.desc()),
    "youngest": (Player.birth_year.desc(), Player.potential.desc()),
}
NOT_LEAGUES = ("rest of world", "row", "international", "national", "free agents", "creation", "generics", "leaguename",
               "saved teams", "youth squad", "world league", "intl")


def _career(db: Session, career_id: int) -> Career:
    career = db.get(Career, career_id)
    if not career:
        raise HTTPException(status_code=404, detail="Career not found")
    return career


_winners = Kept()


def trophy_winners(db: Session, career: Career) -> dict[str, set[int]]:
    """{trophy: ids of the active players who have won it}, real life included."""
    index = career_honours(db, career)
    return _winners.get(career.id, index, lambda: _find_winners(db, career, index))


def _find_winners(db: Session, career: Career, index) -> dict[str, set[int]]:
    base_year = edition_for(career.game_version).base_year
    names, real, out = real_data()["strings"], real_data()["players"], {}
    kinds = {}
    for pid, game_id, born in db.query(Player.id, Player.game_id, Player.birth_year).filter(
            Player.career_id == career.id, Player.is_retired.isnot(True)):
        won = {}
        entry = real.get(str(game_id))
        if entry and entry[0] == born:
            for team, name, years in entry[1]:
                title = trophy_title(names[name])
                if any(real_year_counts(y, base_year, names[team], title) for y in years):
                    won[title] = "individual" if names[team] == "Individual" else "club"
        for h in index.players.get(pid, ()):
            won[h.title] = h.kind
        for title, kind in won.items():
            out.setdefault(title, set()).add(pid)
            kinds[title] = kind
    return dict(sorted(out.items(), key=lambda kv: (-trophy_weight(kv[0], kinds[kv[0]]), -len(kv[1]), kv[0])))


def scout_cards(db: Session, career: Career, players: list[tuple[Player, Club | None]]) -> list[dict]:
    year = current_season_year(db, career.id)
    base_year = edition_for(career.game_version).base_year
    index = career_honours(db, career)
    finder = ClubFinder(club_rows(db, career.id))
    starred = {pid for pid, in db.query(ShortlistEntry.player_id).filter(
        ShortlistEntry.career_id == career.id, ShortlistEntry.is_active)}
    out = []
    for p, club in players:
        won = index.players.get(p.id, []) + real_honours(p, base_year, finder)
        before = finder.by_id.get(p.loan_from_id or p.previous_club_id)
        out.append({
            "id": p.id, "game_id": p.game_id, "known_name": p.known_name, "first_name": p.first_name,
            "last_name": p.last_name, "position": p.position, "secondary_positions": p.secondary_positions,
            "overall": p.overall, "potential": p.potential, "nationality": p.nationality,
            "nation_code": p.nation_code, "gender": p.gender, "foot": p.foot,
            "age": year - p.birth_year if p.birth_year else None,
            "club": club_brief(club), "roles": unpack_roles(p.roles),
            "joined_year": p.joined_on // 10000 if p.joined_on else None,
            "previous_club": club_brief(before), "on_loan": bool(p.loan_from_id),
            "honours": [t | {"icon": resolve_trophy_icon(t["title"])} for t in tally(won, 4)],
            "honours_total": len(won), "shortlisted": p.id in starred,
        })
    return out


@router.get("/careers/{career_id}/scout")
def scout(
    career_id: int,
    q: str | None = None,
    nation: list[str] = Query(default=[]),
    league: list[str] = Query(default=[]),
    club: list[int] = Query(default=[]),
    role: list[int] = Query(default=[]),
    position: list[str] = Query(default=[]),
    trophy: list[str] = Query(default=[]),
    age_min: int | None = None,
    age_max: int | None = None,
    overall_min: int | None = None,
    overall_max: int | None = None,
    potential_min: int | None = None,
    gender: int | None = None,
    sort: str = "overall",
    skip: int = 0,
    limit: int = 30,
    db: Session = Depends(get_db),
):
    """Players that fit every kind of filter. Several nationalities, positions, roles, or leagues and
    clubs widen the search; several trophies narrow it to players who have won all of them.
    A role id finds Role+ and Role++, the id plus 100 only Role++."""
    career = _career(db, career_id)
    year = current_season_year(db, career_id)
    query = db.query(Player.id).outerjoin(Club, Club.id == Player.current_club_id).filter(
        Player.career_id == career_id, Player.is_retired.isnot(True))
    if nation:
        query = query.filter(Player.nationality.in_(nation))
    if league or club:
        query = query.filter(or_(Club.league.in_(league), Player.current_club_id.in_(club)))
    if position:
        spots = [Player.position.in_(position)]
        spots += [(", " + Player.secondary_positions + ",").like(f"%, {pos},%") for pos in position]
        query = query.filter(or_(*spots))
    if role:
        ids = {i for r in role for i in ((r,) if r > PLUS_PLUS else (r, r + PLUS_PLUS))}
        query = query.filter(or_(*[Player.roles.like(f"%,{i},%") for i in ids]))
    if gender is not None:
        query = query.filter(Player.gender == gender)
    for bound, rule in (
        (age_min, lambda v: Player.birth_year <= year - v), (age_max, lambda v: Player.birth_year >= year - v),
        (overall_min, lambda v: Player.overall >= v), (overall_max, lambda v: Player.overall <= v),
        (potential_min, lambda v: Player.potential >= v),
    ):
        if bound is not None:
            query = query.filter(rule(bound))
    ids = [pid for pid, in query.order_by(*SORTS.get(sort, SORTS["overall"]), Player.id)]

    corrected = None
    if q and q.strip():
        names = player_names(db, career)
        found = names.find(q)
        if not found:
            corrected = names.correct(q)
            found = names.find(corrected) if corrected else []
        # A typed name ranks by how well it fits unless the user chose another order
        first, second = (found, set(ids)) if sort == "overall" else (ids, set(found))
        ids = [pid for pid in first if pid in second]
    for title in trophy:
        winners = trophy_winners(db, career).get(title, set())
        ids = [pid for pid in ids if pid in winners]

    page = ids[max(skip, 0):max(skip, 0) + max(1, min(limit, 100))]
    rows = {p.id: (p, c) for p, c in db.query(Player, Club).outerjoin(
        Club, Club.id == Player.current_club_id).filter(Player.id.in_(page))}
    return {"total": len(ids), "corrected": corrected, "players": scout_cards(db, career, [rows[i] for i in page])}


@router.get("/careers/{career_id}/suggest")
def suggest(career_id: int, q: str = "", only: str | None = None, db: Session = Depends(get_db)):
    """What the typed text could mean: players, clubs, leagues, nationalities, roles, positions and
    trophies, the likeliest first. ``only`` keeps one kind, such as ``player``."""
    career = _career(db, career_id)
    if not q.strip():
        return {"suggestions": []}
    out = []

    def add(score: float, prominence: int, **item):
        """Best match first; among equals the one more people would mean."""
        out.append(((score, -prominence, len(out)), item))

    clubs = club_rows(db, career_id)
    leagues = leagues_of(clubs)
    nations = Counter()
    codes = {}
    for name, code, count in db.query(Player.nationality, Player.nation_code, func.count()).filter(
            Player.career_id == career_id, Player.nationality.isnot(None)).group_by(
            Player.nationality, Player.nation_code):
        nations[name] += count
        codes[name] = code
    for score, name in best(q, [n for n, _ in nations.most_common()], lambda n: f"{n}|{NICKNAMES.get(n, n)}", 3):
        add(score, 100, type="nation", id=name, label=name, nation_code=codes[name], sub="Nationality")
    for score, code in best(q, POSITIONS, lambda c: f"{c}|{POSITIONS[c]}", 3):
        add(score, 99, type="position", id=code, label=POSITIONS[code], position=code, sub="Position")
    for score, name in best(q, leagues, _league_names, 3):
        add(score, 97 - leagues.index(name) // 2, type="league", id=name, label=name, sub="League")

    def club_names(c: Club) -> str:
        nickname = CLUB_NICKNAMES.get(c.game_id)
        return f"{c.name}|{nickname}" if nickname else c.name

    for score, c in best(q, [c for c in clubs if c.league in leagues] + [c for c in clubs if c.league not in leagues],
                         club_names, 4):
        playable = c.league in leagues
        add(score + (0 if playable else 1), (c.overall_rating or 0) + 8, type="club", id=c.id, label=c.name,
            game_id=c.game_id, sub=c.league or "Club")
    for score, rid in best(q.replace("+", " "), ROLES, lambda r: f"{ROLES[r][1]} {ROLES[r][0]}", 6):
        pos, name = ROLES[rid]
        if "++" not in q:
            add(score, 90, type="role", id=rid, label=name, position=pos, sub="Role+ or better")
        add(score, 89, type="role", id=rid + PLUS_PLUS, label=f"{name}++", position=pos, sub="Role++ only")
    winners = trophy_winners(db, career)
    for score, title in best(q, winners, lambda t: f"{t}|{NICKNAMES.get(t, t)}", 3):
        count = len(winners[title])
        add(score, 50 + trophy_weight(title, "club") // 2, type="trophy", id=title, label=title,
            icon=resolve_trophy_icon(title), sub=f"{count:,} winner{'s' if count != 1 else ''}")

    names = player_names(db, career)
    most = 12 if only else 6
    text, ids = q, names.find(q)[:most]
    if not ids and (only or not out) and len(q.strip()) >= 4:
        text = names.correct(q) or q
        ids = names.find(text)[:most]
    people = {p.id: p for p in db.query(Player).filter(Player.id.in_(ids))}
    club_by_id = {c.id: c for c in clubs}
    for score, pid in best(text, ids, lambda i: people[i].known_name or "", most):
        p = people[pid]
        club = club_by_id.get(p.current_club_id)
        add(score, p.overall or 0, type="player", id=p.id, label=p.known_name, game_id=p.game_id,
            overall=p.overall, position=p.position, nation_code=p.nation_code, sub=club.name if club else "Free agent")
    out = sorted((s for s in out if only in (None, s[1]["type"])), key=lambda s: s[0])
    return {"suggestions": [item for _, item in out[:12]], "corrected": text if text != q else None}


def _league_names(league: str) -> str:
    """The league's name in the game, and the one everybody uses."""
    title = competition_title_from_name(league)
    return f"{league}|{title}|{NICKNAMES.get(title, title)}"


def leagues_of(clubs: list[Club]) -> list[str]:
    """Playable leagues, the strongest first."""
    seen = {}
    for c in clubs:
        if c.league and c.league not in seen and not any(w in f"{c.league.lower()} " for w in NOT_LEAGUES):
            seen[c.league] = None
    return list(seen)


@remembered(router.get("/careers/{career_id}/scout/options"))
def options(career_id: int, db: Session = Depends(get_db)):
    """Everything the filters can be set to in this career."""
    career = _career(db, career_id)
    nations = Counter()
    codes = {}
    for name, code in db.query(Player.nationality, Player.nation_code).filter(
            Player.career_id == career_id, Player.is_retired.isnot(True), Player.nationality.isnot(None)):
        nations[name] += 1
        codes[name] = code
    winners = trophy_winners(db, career)
    clubs = club_rows(db, career_id)
    leagues = leagues_of(clubs)
    return {
        "nations": [{"id": n, "label": n, "nation_code": codes[n], "count": c} for n, c in sorted(nations.items())],
        "leagues": [{"id": name, "label": name} for name in leagues],
        "clubs": [{"id": c.id, "label": c.name, "game_id": c.game_id}
                  for c in sorted(clubs, key=lambda c: (c.league not in leagues, fold(c.name)))],
        "roles": [{"id": rid, "label": name, "position": pos} for rid, (pos, name) in ROLES.items()],
        "positions": [{"id": code, "label": label} for code, label in POSITIONS.items()],
        "trophies": [{"id": t, "label": t, "count": len(ids), "icon": resolve_trophy_icon(t)}
                     for t, ids in winners.items()],
    }


@router.get("/careers/{career_id}/shortlist")
def get_shortlist(career_id: int, db: Session = Depends(get_db)):
    """The starred players, last starred first, with what has changed since."""
    career = _career(db, career_id)
    rows = db.query(ShortlistEntry, Player, Club).join(Player, Player.id == ShortlistEntry.player_id).outerjoin(
        Club, Club.id == Player.current_club_id).filter(
        ShortlistEntry.career_id == career_id, ShortlistEntry.is_active).order_by(ShortlistEntry.id.desc()).all()
    clubs = {c.id: club_brief(c) for c in club_rows(db, career_id)}
    index = career_honours(db, career)
    out = []
    for (entry, player, _), card in zip(rows, scout_cards(db, career, [(p, c) for _, p, c in rows])):
        first = entry.history[0]
        fresh = shortlist.won_since(entry, index.players.get(player.id, []))
        out.append(card | {
            "is_retired": bool(player.is_retired),
            "since": first["date"], "season_label": season_label(entry.season_year),
            "overall_change": (player.overall or 0) - (first["overall"] or 0),
            "potential_change": (player.potential or 0) - (first["potential"] or 0),
            "history": [h | {"club": clubs.get(h["club_id"])} for h in entry.history],
            "won_since": [t | {"icon": resolve_trophy_icon(t["title"])} for t in tally(fresh)],
        })
    return {"players": out}


@router.post("/careers/{career_id}/shortlist/{player_id}")
def star(career_id: int, player_id: int, db: Session = Depends(get_db)):
    career = _career(db, career_id)
    player = db.query(Player).filter(Player.career_id == career_id, Player.id == player_id).first()
    if not player:
        raise HTTPException(status_code=404, detail="Player not found")
    shortlist.add(db, career, player, current_season_year(db, career_id))
    return {"success": True}


@router.delete("/careers/{career_id}/shortlist/{player_id}")
def unstar(career_id: int, player_id: int, db: Session = Depends(get_db)):
    db.query(ShortlistEntry).filter(
        ShortlistEntry.career_id == career_id, ShortlistEntry.player_id == player_id).update({"is_active": False})
    db.commit()
    return {"success": True}
