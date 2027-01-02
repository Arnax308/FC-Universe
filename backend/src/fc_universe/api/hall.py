"""The hall of fame: the best eleven and the records of everything the user has managed."""

from collections import defaultdict

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from fc_universe.api.common import resolve_trophy_icon, season_label
from fc_universe.api.fixtures import _clubs, fixture_dict
from fc_universe.api.stats import club_seasons, player_brief
from fc_universe.api.story import _career, _chapters, _deal_rows
from fc_universe.api.remember import remembered
from fc_universe.database import get_db
from fc_universe.models import Career, Competition, CompetitionFixture, Player, PlayerMove, PlayerRating, Season
from fc_universe.services.awards import MIN_GAMES_SHARE
from fc_universe.services.best_xi import FORMATIONS, line_up
from fc_universe.services.deals import career_deals, managed_clubs
from fc_universe.services.honours import career_honours, club_spells

router = APIRouter(tags=["hall of fame"])

TOTALS = ("appearances", "goals", "assists", "clean_sheets")
TROPHY_POINTS, AWARD_POINTS = 12, 15


def season_points(line: dict, is_keeper: bool) -> float:
    """What a season was worth: games, goals, assists, a keeper's clean sheets and how well they played."""
    rated = sum((c["appearances"] or 0) * ((c["avg_rating"] or 6.5) - 6.5) for c in line["competitions"])
    return ((line["appearances"] or 0) + 4 * (line["goals"] or 0) + 3 * (line["assists"] or 0)
            + (3 * (line["clean_sheets"] or 0) if is_keeper else 0) + max(0.0, rated))


def _squads(db: Session, career: Career, chapters: list[dict]) -> dict[str, dict[int, float]]:
    """{chapter: {player id: share of it they were there}} by the dates in the save. A season is
    looked at on 1 November and 1 March: a chapter the user left halfway only on the first."""
    clubs = {c["club"]["id"] for c in chapters}
    moves = defaultdict(list)
    for m in db.query(PlayerMove).filter(PlayerMove.career_id == career.id):
        moves[m.player_id].append(m)
    movers = {pid for pid, ms in moves.items() if any(m.to_club_id in clubs for m in ms)}
    columns = (Player.id, Player.joined_on, Player.current_club_id, Player.previous_club_id, Player.loan_from_id)
    days = {}
    for c in chapters:
        both = [c["year"] * 10000 + 1101, (c["year"] + 1) * 10000 + 301]
        half = both[:1] if c["left_midseason"] else both[1:] if c["joined_midseason"] else both
        days[c["id"]] = [d for d in half if d <= (career.game_date or d)]
    out = {c["id"]: {} for c in chapters}
    for p in db.query(*columns).filter(Player.career_id == career.id):
        if p.id not in movers and not clubs & {p.current_club_id, p.previous_club_id, p.loan_from_id}:
            continue
        spells = [s for s in club_spells(p, moves[p.id]) if s[0] in clubs]
        for c in chapters:
            there = [d for d in days[c["id"]] if any(s[0] == c["club"]["id"] and s[1] <= d <= s[2] for s in spells)]
            if there:
                out[c["id"]][p.id] = len(there) / 2
    return out


def _people(db: Session, career: Career, chapters: list[dict]) -> dict[int, dict]:
    """Everyone who played for the user: what they did in which seasons, and what they won there."""
    lines = {}
    for club_id in {c["club"]["id"] for c in chapters}:
        for s in club_seasons(career.id, club_id, db)["seasons"]:
            lines[(club_id, s["season_year"])] = {e["player"]["id"]: e for e in s["squad"] if e["player"]}
    squads = _squads(db, career, chapters)
    ids = {pid for squad in (*squads.values(), *lines.values()) for pid in squad}
    players = {}
    for chunk in (list(ids)[i:i + 500] for i in range(0, len(ids), 500)):
        players |= {p.id: p for p in db.query(Player).filter(Player.id.in_(chunk))}

    honours, ours = career_honours(db, career).players, {}
    for c in chapters:
        ours[(c["club"]["id"], c["season_label"])] = {t["competition_id"] for t in c["trophies"]}
    people = {}
    for pid, p in players.items():
        seasons, points, best = [], 0.0, defaultdict(float)
        for c in reversed(chapters):  # oldest first
            club = c["club"]["id"]
            line, share = lines.get((club, c["year"]), {}).get(pid), squads[c["id"]].get(pid, 0)
            if not line and not share:
                continue
            # With no numbers on file all that counts is being there, a little more for better players
            worth = max(season_points(line, p.position == "GK") if line else 0, 1.2 * max((p.overall or 0) - 65, 2) * share)
            points += worth
            best[club] += worth
            seasons.append({"chapter": c["id"], "year": c["year"], "season_label": c["season_label"], "club": c["club"],
                            "line": line, "most": max((e["appearances"] or 0 for e in lines.get((club, c["year"]), {}).values()), default=0)})
        if not seasons:
            continue
        won, awards = defaultdict(int), []
        for h in honours.get(pid, ()):
            if h.real or (h.club_id, h.season) not in ours:
                continue
            if h.kind == "individual":
                awards.append({"name": h.title, "season_label": h.season, "icon": resolve_trophy_icon(h.title)})
                best[h.club_id] += AWARD_POINTS
            elif h.competition_id in ours[(h.club_id, h.season)]:
                won[h.title] += 1
                best[h.club_id] += TROPHY_POINTS
        points += AWARD_POINTS * len(awards) + TROPHY_POINTS * sum(won.values())
        played = [s["line"] for s in seasons if s["line"]]
        people[pid] = {
            "player": p, "points": points, "by_club": best, "seasons": seasons, "awards": awards, "trophies": won,
            **{k: sum(line[k] or 0 for line in played) if any(line[k] is not None for line in played) else None for k in TOTALS},
        }
    return people


def _card(person: dict, clubs: dict[int, dict], here: int | None) -> dict:
    """A person for the page, in the shirt of the club they did the most for."""
    p = person["player"]
    spells = []
    for s in person["seasons"]:
        if not spells or spells[-1]["club"]["id"] != s["club"]["id"]:
            spells.append({"club": s["club"], "seasons": []})
        spells[-1]["seasons"].append(s["season_label"])
    rated = [(c["appearances"] or 0, c["avg_rating"]) for s in person["seasons"] if s["line"]
             for c in s["line"]["competitions"] if c["avg_rating"] and c["appearances"]]
    return {
        **player_brief(p), "number": p.jersey_number, "secondary_positions": p.secondary_positions,
        "club": clubs[max(person["by_club"], key=person["by_club"].get)], "spells": spells,
        **{k: person[k] for k in TOTALS}, "still_here": p.current_club_id == here,
        "avg_rating": round(sum(n * r for n, r in rated) / sum(n for n, _ in rated), 2) if rated else None,
        "awards": person["awards"],
        "trophies": [{"name": t, "count": n, "icon": resolve_trophy_icon(t)} for t, n in
                     sorted(person["trophies"].items(), key=lambda x: -x[1])],
    }


def _player_records(db: Session, career: Career, people: dict[int, dict]) -> tuple[list[dict], list[dict]]:
    """(the best totals, the best single seasons): [{key, player id, value, ...}]."""
    def first(key, value, least=1):
        pid = max(people, key=lambda i: (value(people[i]) or 0, people[i]["appearances"] or 0, people[i]["points"]), default=None)
        return [{"key": key, "player_id": pid, "value": value(people[pid])}] if pid and (value(people[pid]) or 0) >= least else []

    totals = [r for k in TOTALS for r in first(k, lambda p, k=k: p[k])]
    totals += first("trophies", lambda p: sum(p["trophies"].values()), 2) + first("awards", lambda p: len(p["awards"]), 2)

    singles = []
    played = [(pid, s) for pid, p in people.items() for s in p["seasons"] if s["line"]]
    for key in ("goals", "assists", "clean_sheets", "avg_rating"):
        pool = [(pid, s) for pid, s in played if s["line"][key]
                and (key != "avg_rating" or (s["line"]["appearances"] or 0) >= max(10, MIN_GAMES_SHARE * s["most"]))]
        if pool:
            pid, s = max(pool, key=lambda x: (x[1]["line"][key], x[1]["line"]["appearances"] or 0))
            singles.append({"key": key, "player_id": pid, "value": s["line"][key], "season_label": s["season_label"],
                            "club": s["club"], "chapter": s["chapter"]})
    return totals, singles + _rating_records(db, career, people)


def _rating_records(db: Session, career: Career, people: dict[int, dict]) -> list[dict]:
    """Who was rated highest while with the user, and who came on the most."""
    ratings = defaultdict(list)
    for chunk in (list(people)[i:i + 500] for i in range(0, len(people), 500)):
        for r in db.query(PlayerRating).filter(PlayerRating.player_id.in_(chunk)).order_by(PlayerRating.date):
            if r.date <= (career.game_date or r.date):
                ratings[r.player_id].append((r.date, r.overall))
    peak, climb = None, None
    for pid, person in people.items():
        stays = []  # seasons in a row at the same club
        for s in person["seasons"]:
            if stays and stays[-1][-1]["year"] + 1 == s["year"] and stays[-1][-1]["club"]["id"] == s["club"]["id"]:
                stays[-1].append(s)
            else:
                stays.append([s])
        for stay in stays:
            first, last = stay[0]["year"] * 10000 + 701, (stay[-1]["year"] + 1) * 10000 + 701
            known = [o for d, o in ratings[pid] if first <= d <= last]
            if not known:
                continue
            high = {"player_id": pid, "club": stay[-1]["club"], "chapter": stay[-1]["chapter"]}
            if not peak or max(known) > peak["value"]:
                peak = {"key": "overall", "value": max(known), **high}
            gain = known[-1] - known[0]
            if gain >= 3 and (not climb or (gain, known[-1]) > (climb["value"], climb["to"])):
                climb = {"key": "growth", "value": gain, "from": known[0], "to": known[-1], **high}
    return [r for r in (peak, climb) if r]


def _season_records(chapters: list[dict]) -> list[dict]:
    """The best seasons. A half season can't beat a whole one on totals, so only its win rate needs a lower limit."""
    def first(key, value, pool, best=max):
        pool = [c for c in pool if value(c)]
        if not pool:
            return []
        c = best(pool, key=value)
        return [{"key": key, "value": value(c), "club": c["club"], "season_label": c["season_label"], "chapter": c["id"],
                 "trophies": [{"name": t["name"], "icon": t["icon"]} for t in c["trophies"]] if key == "trophies" else []}]

    full = [c for c in chapters if c["matches"] >= 15]
    return [*first("trophies", lambda c: len(c["trophies"]), chapters), *first("wins", lambda c: c["wins"], chapters),
            *first("win_rate", lambda c: round(100 * c["wins"] / c["matches"]), full),
            *first("goals", lambda c: c["goals_for"], chapters),
            *first("defence", lambda c: round(c["goals_against"] / c["matches"], 2), full, min)]


def _match_records(db: Session, career: Career, chapters: list[dict]) -> dict | None:
    """The matches to remember, from seasons the user had from start to finish and whose results are on file."""
    f = CompetitionFixture
    names = {c.id: c.name for c in db.query(Competition).filter(Competition.career_id == career.id)}
    seasons = {s.year: s.id for s in db.query(Season).filter(Season.career_id == career.id)}
    played = []
    covered = []
    for c in reversed(chapters):
        if c["left_midseason"] or c["joined_midseason"]:
            continue
        club = c["club"]["id"]
        games = db.query(f).filter(f.career_id == career.id, f.season_id == seasons.get(c["year"]), f.status.isnot(None),
                                   (f.home_club_id == club) | (f.away_club_id == club)).order_by(f.date, f.time).all()
        if games:
            covered.append(c["season_label"])
        for m in games:
            mine, theirs = (m.home_goals, m.away_goals) if m.home_club_id == club else (m.away_goals, m.home_goals)
            played.append((m, mine, theirs, club, c["season_label"]))
    if len(played) < 10:  # a handful of results makes no records
        return None

    picks = {"win": max(played, key=lambda g: (g[1] - g[2], g[1])), "loss": max(played, key=lambda g: (g[2] - g[1], g[2])),
             "goals": max(played, key=lambda g: (g[1] + g[2], g[1] - g[2]))}
    picks = {k: g for k, g in picks.items() if k == "goals" or (g[1] > g[2]) == (k == "win") and g[1] != g[2]}
    if picks["goals"] is picks.get("win"):
        del picks["goals"]
    clubs = _clubs(db, {i for g in picks.values() for i in (g[0].home_club_id, g[0].away_club_id)})

    def run(goes_on):
        best, now = [], []
        for g in played:
            # A run ends with a change of club
            now = ([*now, g] if not now or now[-1][3] == g[3] else [g]) if goes_on(g) else []
            best = now if len(now) > len(best) else best
        return {"length": len(best), "club": next(c["club"] for c in chapters if c["club"]["id"] == best[0][3]),
                "from": best[0][0].date, "to": best[-1][0].date} if len(best) > 1 else None

    return {
        "covered": covered,
        "matches": [{"key": k, "season_label": g[4], "club_id": g[3],
                     "match": fixture_dict(g[0], clubs, competition=names.get(g[0].competition_id))} for k, g in picks.items()],
        "winning": run(lambda g: g[1] > g[2]), "unbeaten": run(lambda g: g[1] >= g[2]),
    }


@remembered(router.get("/careers/{career_id}/hall-of-fame"))
def hall_of_fame(career_id: int, db: Session = Depends(get_db)):
    """The best eleven in each formation, every club's greatest player, and all kinds of records."""
    career = _career(db, career_id)
    chapters = [c for c in _chapters(db, career_id) if c["matches"]]
    people = _people(db, career, chapters) if chapters else {}
    clubs = {c["club"]["id"]: c["club"] for c in reversed(chapters)}  # in the order the user had them
    here = next((c["club"]["id"] for c in chapters if c["is_current"]), None)

    pool = [(pid, p["points"], p["player"].position, p["player"].secondary_positions) for pid, p in people.items()]
    teams = []
    for name, spots in FORMATIONS.items():
        team, worth = line_up(pool, spots)
        teams.append((worth, {"name": name, "spots": [
            {"position": pos, "left": left, "top": top, "player_id": pid} for (pos, left, top), pid in zip(spots, team)]}))
    best = max(teams, key=lambda t: t[0])[1]["name"] if people else None

    legends = []
    for club_id, club in clubs.items():
        pid = max((i for i, p in people.items() if p["by_club"].get(club_id)), key=lambda i: people[i]["by_club"][club_id], default=None)
        if pid:
            person = people[pid]
            there = [s for s in person["seasons"] if s["club"]["id"] == club_id]
            legends.append({"club": club, "player_id": pid, "seasons": [s["season_label"] for s in there],
                            **{k: sum(s["line"][k] or 0 for s in there if s["line"]) for k in TOTALS}})

    totals, singles = _player_records(db, career, people)
    managed = managed_clubs(db, career)
    deals = [d for d in career_deals(db, career) if d.fee]
    bought = max((d for d in deals if d.to_id in managed.get(d.year, ())), key=lambda d: d.fee, default=None)
    sold = max((d for d in deals if d.from_id in managed.get(d.year, ())), key=lambda d: d.fee, default=None)
    wanted = {s["player_id"] for _, t in teams for s in t["spots"]} | {r["player_id"] for r in (*legends, *totals, *singles)}
    with_stats = {s["chapter"] for p in people.values() for s in p["seasons"] if s["line"]}
    return {
        "manager_name": career.manager_name, "star": max(people, key=lambda i: people[i]["points"], default=None), "formation": best, "formations": [t for _, t in teams],
        "people": {pid: _card(people[pid], clubs, here) for pid in wanted if pid},
        "legends": legends, "totals": totals, "single_seasons": singles,
        "signing": _deal_rows(db, career, [bought], managed, set())[0] if bought else None,
        "sale": _deal_rows(db, career, [sold], managed, set())[0] if sold else None,
        "seasons": _season_records(chapters), "results": _match_records(db, career, chapters),
        "without_stats": [{"season_label": c["season_label"], "club": c["club"]["name"]} for c in reversed(chapters) if c["id"] not in with_stats],
        "half_seasons": any((c["joined_midseason"] or c["left_midseason"]) and c["id"] in with_stats for c in chapters),
        "clubs": len(clubs), "years": len({c["year"] for c in chapters}),
    }
