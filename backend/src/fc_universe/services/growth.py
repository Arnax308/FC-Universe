"""Player growth: what every rating was, when, and who came on the most.

The save only holds today's ratings, so each sync keeps the ones that changed. Two things in EA's
files reach further back: the save notes how good the user's own squad was when the season began
(career_playergrowthuserseason), and the squad file next to it holds the ratings a career starts from.
"""

import logging
import re
from collections import defaultdict
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from sqlalchemy import func
from sqlalchemy.orm import Session

from fc_universe.models import Career, Player, PlayerRating
from fc_universe.parser.editions import edition_for

logger = logging.getLogger(__name__)

SQUAD_FILE = re.compile(r"Squads(\d{14})\d*")
EARLY = 200  # yyyymmdd: a career first synced by 1 September needs no squad file


@lru_cache(maxsize=4)
def _squad_file_ratings(path: str, modified: float, label: str) -> dict[int, tuple[int, int]]:
    from fc_universe.parser.fbchunks import FbChunksParser

    return FbChunksParser().read_squad_ratings(Path(path), edition_for(label))


def squad_file_for(career: Career) -> Path | None:
    """The newest squad file from before the career was first seen: the one it most likely started with."""
    if not career.save_file_path:
        return None
    save = Path(career.save_file_path)
    seen = [career.created_at or datetime.utcnow()]
    if save.is_file():
        seen.append(datetime.fromtimestamp(save.stat().st_mtime))
    limit = min(seen).strftime("%Y%m%d%H%M%S")
    files = {m[1]: f for f in save.parent.glob("Squads*") if (m := SQUAD_FILE.fullmatch(f.name)) and m[1] <= limit}
    return files[max(files)] if files else None


def record_ratings(db: Session, career: Career, before: dict[int, tuple[int, int]], before_date: int | None,
                   season_start: list[dict], season_year: int, today: int | None) -> int:
    """Keep today's ratings where they changed, and fill in what is known about earlier days.

    ``before`` is what the last sync (on ``before_date``) had stored, by player id; ``season_start``
    holds the save's rows on the user's squad at the start of ``season_year``. Returns the rows added.
    """
    if not today:
        return 0
    players = {p.game_id: p for p in db.query(Player.id, Player.game_id, Player.overall, Player.potential,
                                              Player.joined_on).filter(Player.career_id == career.id)}
    mine = db.query(PlayerRating).join(Player, Player.id == PlayerRating.player_id).filter(Player.career_id == career.id)
    # A save from an earlier day (an older slot loaded again) is compared with what was known by then
    latest = (mine.filter(PlayerRating.date <= today)
              .with_entities(PlayerRating.player_id, func.max(PlayerRating.date).label("date"))
              .group_by(PlayerRating.player_id).subquery())
    last = {pid: (date, overall) for pid, date, overall in db.query(
        PlayerRating.player_id, PlayerRating.date, PlayerRating.overall).join(
        latest, (latest.c.player_id == PlayerRating.player_id) & (latest.c.date == PlayerRating.date))}

    career_start = edition_for(career.game_version).base_year * 10000 + 701
    season_date = season_year * 10000 + 701
    on_file = {tuple(r) for r in mine.filter(PlayerRating.date.in_({career_start, season_date, today, before_date or 0}))
               .with_entities(PlayerRating.player_id, PlayerRating.date)}
    on_file |= {(r.player_id, r.date) for r in _own_rows(db, [players[g].id for g in
                (s.get("ykFq") for s in season_start) if g in players])}
    rows = []

    def add(player_id, date, overall, potential):
        if overall and (player_id, date) not in on_file:
            on_file.add((player_id, date))
            last[player_id] = max(last.get(player_id, (0, 0)), (date, overall))
            rows.append(dict(player_id=player_id, date=date, overall=overall, potential=potential))

    first_seen = min(filter(None, (today, before_date, mine.filter(PlayerRating.potential.isnot(None)).with_entities(
        func.min(PlayerRating.date)).scalar())))
    synced = set(last)
    for row in season_start:  # the user's squad, from the day the season or their contract began
        player = players.get(row.get("ykFq"))
        if player:
            date = max(season_date, player.joined_on or 0)
            if date <= today:
                add(player.id, date, row.get("VvuV"), None)
    if before_date and before_date <= today:  # synced before ratings were kept
        for player_id, (overall, potential) in before.items():
            if player_id not in synced:
                add(player_id, before_date, overall, potential)
    for player in players.values():
        if player.overall and last.get(player.id, (0, 0))[1] != player.overall:
            add(player.id, today, player.overall, player.potential)
    for game_id, (overall, potential) in _career_start(career, career_start, first_seen).items():
        if game_id in players:
            add(players[game_id].id, career_start, overall, potential)
    if rows:
        db.bulk_insert_mappings(PlayerRating, rows)
    return len(rows)


def _own_rows(db: Session, player_ids: list[int]) -> list[PlayerRating]:
    return db.query(PlayerRating).filter(PlayerRating.player_id.in_(player_ids)).order_by(PlayerRating.date).all()


def _career_start(career: Career, start: int, first_seen: int) -> dict[int, tuple[int, int]]:
    """Ratings from before a career was first synced; empty if that was right at the start."""
    from fc_universe.services.import_service import GENERATED_PLAYER_ID_START

    if first_seen < start + EARLY:
        return {}
    path = squad_file_for(career)
    if not path:
        return {}
    try:
        ratings = _squad_file_ratings(str(path), path.stat().st_mtime, career.game_version)
    except Exception:
        logger.exception(f"Could not read squad file {path.name}")
        return {}
    return {gid: r for gid, r in ratings.items() if gid < GENERATED_PLAYER_ID_START}


def player_growth(db: Session, career: Career, player: Player) -> list[dict]:
    """Every rating on file for a player, oldest first, ending with today's."""
    today = career.game_date
    points = [{"date": r.date, "overall": r.overall} for r in _own_rows(db, [player.id]) if not today or r.date <= today]
    if points and today and player.overall and not player.is_retired and points[-1]["date"] < today:
        points.append({"date": today, "overall": player.overall})
    return points


def _histories(db: Session, player_ids: list[int], until: int) -> dict[int, list[PlayerRating]]:
    out = defaultdict(list)
    for r in _own_rows(db, player_ids):
        if r.date <= until:
            out[r.player_id].append(r)
    return out


def _season_starts(history: dict[int, list[PlayerRating]], year: int) -> dict[int, PlayerRating]:
    """Everyone's rating when a season began, or the first one known after that."""
    start, spring = year * 10000 + 701, year * 10000 + 501
    # Older ratings only count if a sync shortly before the season would have updated them
    synced_in_spring = any(spring <= r.date < start for rows in history.values() for r in rows)
    out = {}
    for pid, rows in history.items():
        earlier = [r for r in rows if r.date <= start and (synced_in_spring or r.date >= spring)]
        first = earlier[-1] if earlier else next((r for r in rows if r.date > start), None)
        if first:
            out[pid] = first
    return out


def best_riser(db: Session, career: Career, player_ids: list[int], year: int) -> tuple[int, int, int] | None:
    """(player id, rating before, rating after) of whoever came on the most in a season, as far as
    syncs during it can tell."""
    history = _histories(db, player_ids, min(career.game_date or 99999999, (year + 1) * 10000 + 701))
    climbs = [(pid, first.overall, history[pid][-1].overall) for pid, first in _season_starts(history, year).items()
              if history[pid][-1].overall > first.overall]
    return max(climbs, key=lambda c: (c[2] - c[1], c[2]), default=None)


def squad_growth(db: Session, career: Career, club_id: int, season_year: int) -> list[dict]:
    """[{player, season, career}] for a club's squad. ``season`` and ``career`` say what the player's
    rating was when the season and the career began, or on the first day after that we know of."""
    squad = {p.id: p for p in db.query(Player).filter(Player.career_id == career.id, Player.current_club_id == club_id)}
    history = _histories(db, list(squad), career.game_date or 99999999)
    starts = _season_starts(history, season_year)

    def since(row, player):
        return {"date": row.date, "overall": row.overall, "gain": player.overall - row.overall}

    out = []
    for pid, rows in history.items():
        player = squad[pid]
        if not player.overall:
            continue
        out.append({"player": player, "season": since(starts[pid], player) if pid in starts else None, "career": since(rows[0], player)})
    return out
