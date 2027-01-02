"""Season awards computed from the stats FC Universe has tracked.

The save's own award tables (career_playerawards) are empty, so the Ballon d'Or,
Golden Boots and Players of the Season are decided here from each completed season's numbers:

* Golden Boot / Playmaker / Golden Glove - most league goals / assists / clean sheets.
* Player of the Season (league) - best league average rating among players with at least
  40% of the games.
* Club Player of the Season - best all-competition score at each club the user managed.
* Ballon d'Or (and Ballon d'Or Féminin) - all-competition output plus rating plus team honours.
"""

from collections import defaultdict, namedtuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from fc_universe.models import (
    Club, ManagerSeasonHistory, Player, PlayerCompetitionStats, PlayerSeasonStats, Season, TimelineEvent,
)
from fc_universe.services.competitions import honour_weight

# Share of a competition's games a player needs before their average rating counts. FC 26's own
# rating table applies such a cut; FC 27 lists everyone, including one-game wonders.
MIN_GAMES_SHARE = 0.4

# Plain columns rather than full objects: FC 27 has ~15,000 lines a season.
STAT_COLUMNS = ("player_id", "season_id", "club_id", "comp_obj_id", "competition_name", "competition_type",
                "appearances", "goals", "assists", "clean_sheets", "avg_rating")
Line = namedtuple("Line", STAT_COLUMNS)

COMP_WEIGHT = {"league": 1.0, "continental": 1.3, "cup": 0.6}


def _num(v):
    return v or 0


def player_score(rows: list[PlayerCompetitionStats], is_gk: bool) -> float:
    """All-competition output: goals and assists (weighted by competition), keeper clean sheets
    and the best league rating."""
    score, best_rating = 0.0, None
    for r in rows:
        w = COMP_WEIGHT.get(r.competition_type or "cup", 0.6)
        score += (_num(r.goals) * 4 + _num(r.assists) * 3) * w
        if is_gk:
            score += _num(r.clean_sheets) * 3 * w
        if r.avg_rating and r.competition_type == "league":
            best_rating = max(best_rating or 0, r.avg_rating)
    if best_rating:
        score += max(0.0, best_rating - 6.8) * 15
    return score


def completed_season_years(db: Session, career_id: int) -> list[int]:
    current = db.query(Season).filter(Season.career_id == career_id, Season.is_current.is_(True)).first()
    years = [y for (y,) in db.query(Season.year).filter(Season.career_id == career_id)]
    return sorted(y for y in years if current is None or y < current.year)


def compute_awards(db: Session, career_id: int, years: list[int] | None = None) -> dict[int, list[dict]]:
    """{season_year: [award, ...]} for completed seasons. An award is
    {key, name, scope, competition, player_id, club_id, value, podium: [...]}."""
    years = completed_season_years(db, career_id) if years is None else years
    if not years:
        return {}
    seasons = {s.id: s.year for s in db.query(Season).filter(Season.career_id == career_id, Season.year.in_(years))}
    rows = (
        db.query(*[getattr(PlayerCompetitionStats, c) for c in STAT_COLUMNS])
        .filter(PlayerCompetitionStats.career_id == career_id, PlayerCompetitionStats.season_id.in_(seasons))
        .order_by(PlayerCompetitionStats.id)  # settles ties the same way every time
    )
    rows = [Line(*r) for r in rows]
    if not rows:
        return {}
    listed = select(PlayerCompetitionStats.player_id).where(PlayerCompetitionStats.career_id == career_id)
    players = {p.id: p for p in db.query(Player.id, Player.gender, Player.position).filter(Player.id.in_(listed))}

    # Squad membership per season, so team honours count toward individual awards
    tenure = defaultdict(set)  # (player_id, year) -> {club ids incl. national team}
    for player_id, season_id, *teams in db.query(
        PlayerSeasonStats.player_id, PlayerSeasonStats.season_id, PlayerSeasonStats.club_id,
        PlayerSeasonStats.national_team_id,
    ).filter(PlayerSeasonStats.season_id.in_(seasons)):
        if player_id in players:
            tenure[(player_id, seasons[season_id])].update(t for t in teams if t)
    for r in rows:
        if r.club_id:
            tenure[(r.player_id, seasons[r.season_id])].add(r.club_id)

    honours = defaultdict(list)  # (club_id, year) -> [(name, weight)]
    for e, comp_name, comp_type in _trophy_events(db, career_id, seasons):
        honours[(e.related_club_id, seasons[e.season_id])].append(honour_weight(comp_name, comp_type))

    managed = defaultdict(set)  # year -> managed club ids
    for h in db.query(ManagerSeasonHistory).filter(ManagerSeasonHistory.career_id == career_id):
        if h.club_id and h.season_id in seasons and (h.matches or 0) > 0:
            managed[seasons[h.season_id]].add(h.club_id)

    by_season = defaultdict(list)
    for r in rows:
        by_season[seasons[r.season_id]].append(r)

    out = {}
    for year, season_rows in by_season.items():
        awards = []
        by_comp = defaultdict(list)
        by_player = defaultdict(list)
        for r in season_rows:
            by_comp[(r.comp_obj_id, r.competition_name, r.competition_type)].append(r)
            by_player[r.player_id].append(r)

        def entry(r, value):
            return {"player_id": r.player_id, "club_id": r.club_id, "value": value}

        # League awards
        for (comp_obj, comp_name, comp_type), comp_rows in by_comp.items():
            if comp_type != "league" or not comp_name:
                continue
            for key, label, field, minimum in (
                ("golden_boot", "Golden Boot", "goals", 1),
                ("playmaker", "Playmaker of the Season", "assists", 1),
                ("golden_glove", "Golden Glove", "clean_sheets", 1),
            ):
                ranked = sorted(
                    (r for r in comp_rows if _num(getattr(r, field)) >= minimum),
                    key=lambda r: (-_num(getattr(r, field)), _num(r.appearances)),
                )
                if ranked:
                    awards.append({
                        "key": f"{key}:{comp_obj}", "name": label, "scope": "league", "competition": comp_name,
                        **entry(ranked[0], getattr(ranked[0], field)),
                        "podium": [entry(r, getattr(r, field)) for r in ranked[:3]],
                    })
            enough = MIN_GAMES_SHARE * max(_num(r.appearances) for r in comp_rows)
            rated = sorted((r for r in comp_rows if r.avg_rating and _num(r.appearances) >= enough), key=lambda r: (-r.avg_rating, -_num(r.appearances)))
            if rated:
                awards.append({
                    "key": f"player_of_season:{comp_obj}", "name": "Player of the Season", "scope": "league",
                    "competition": comp_name, **entry(rated[0], rated[0].avg_rating),
                    "podium": [entry(r, r.avg_rating) for r in rated[:3]],
                })

        # Ballon d'Or: output + rating + team honours, men and women separately
        scored = defaultdict(list)
        for pid, prow in by_player.items():
            p = players.get(pid)
            if not p:
                continue
            s = player_score(prow, p.position == "GK")
            s += sum(sum(honours.get((cid, year), [])) for cid in tenure.get((pid, year), ()))
            main = max(prow, key=lambda r: _num(r.appearances))
            scored[p.gender or 0].append({"player_id": pid, "club_id": main.club_id, "value": round(s, 1)})
        for gender, label in ((0, "Ballon d'Or"), (1, "Ballon d'Or Féminin")):
            ranked = sorted(scored.get(gender, []), key=lambda e: -e["value"])
            if ranked and ranked[0]["value"] > 0:
                awards.append({
                    "key": f"ballon_dor:{gender}", "name": label, "scope": "world", "competition": None,
                    **ranked[0], "podium": ranked[:3],
                })

        # Club Player of the Season for the user's clubs
        for club_id in managed.get(year, ()):
            squad = {r.player_id for r in season_rows if r.club_id == club_id}
            ranked = sorted(
                ({"player_id": pid, "club_id": club_id,
                  "value": round(player_score([r for r in prow if r.club_id == club_id],
                                              players[pid].position == "GK"), 1)}
                 for pid, prow in by_player.items() if pid in players and pid in squad),
                key=lambda e: -e["value"],
            )
            if ranked and ranked[0]["value"] > 0:
                awards.append({
                    "key": f"club_player_of_season:{club_id}", "name": "Club Player of the Season",
                    "scope": "club", "competition": None, **ranked[0], "podium": ranked[:3],
                })
        out[year] = awards
    return out


def _trophy_events(db: Session, career_id: int, seasons: dict[int, int]):
    from fc_universe.models import Competition
    return (
        db.query(TimelineEvent, Competition.name, Competition.type)
        .outerjoin(Competition, Competition.id == TimelineEvent.related_competition_id)
        .filter(
            TimelineEvent.career_id == career_id,
            TimelineEvent.event_type.in_(("trophy", "honour")),
            TimelineEvent.season_id.in_(seasons),
            TimelineEvent.related_club_id.isnot(None),
        )
        .all()
    )


def club_names(db: Session, ids) -> dict[int, Club]:
    ids = {i for i in ids if i}
    return {c.id: c for c in db.query(Club).filter(Club.id.in_(ids))} if ids else {}
