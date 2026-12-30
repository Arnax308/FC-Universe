"""What makes a club's page its own: the names in its record book, and its derby."""

from collections import defaultdict

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from fc_universe.models import (
    Career, Club, ClubSeasonStats, CompetitionFixture, Player, PlayerCompetitionStats, Season, Transfer,
)
from fc_universe.services.honours import career_honours

RECORDS = ("goals", "assists", "appearances", "clean_sheets")


def record_book(db: Session, career: Career, club: Club) -> dict:
    """Totals for the club over every season on file: {"since": year, "records": {stat: (player, total)}}."""
    s = PlayerCompetitionStats
    ours = (s.career_id == career.id, s.club_id == club.id)
    totals = db.query(s.player_id, *[func.sum(getattr(s, k)) for k in RECORDS]).filter(*ours).group_by(s.player_id).all()
    since = db.query(func.min(Season.year)).join(s, s.season_id == Season.id).filter(*ours).scalar()

    best = {}
    for i, stat in enumerate(RECORDS, 1):
        # A tie goes to whoever played more
        row = max((r for r in totals if r[i]), key=lambda r: (r[i], r[3] or 0), default=None)
        if row:
            best[stat] = (row[0], int(row[i]))
    titles = defaultdict(int)
    for pid, honours in career_honours(db, career).players.items():
        count = sum(h.club_id == club.id and h.kind == "club" and not h.real for h in honours)
        if count:
            titles[pid] = count
    if titles:
        played = {r[0]: r[3] or 0 for r in totals}
        pid = max(titles, key=lambda p: (titles[p], played.get(p, 0), -p))
        best["trophies"] = (pid, titles[pid])

    def dearest(side):
        return db.query(Transfer).filter(Transfer.career_id == career.id, side == club.id, Transfer.fee > 0,
                                         Transfer.player_id.isnot(None)).order_by(Transfer.fee.desc()).first()

    for key, deal in (("signing", dearest(Transfer.to_club_id)), ("sale", dearest(Transfer.from_club_id))):
        if deal:
            best[key] = (deal.player_id, deal.fee)
    players = {p.id: p for p in db.query(Player).filter(Player.id.in_({pid for pid, _ in best.values()}))}
    return {"since": since, "records": {k: (players[pid], v) for k, (pid, v) in best.items() if pid in players}}


def rivalry(db: Session, career: Career, club: Club) -> dict | None:
    """The club against its rival: every match on file, and how the two compare in this career."""
    rival = club.rival_team_id and db.query(Club).filter(
        Club.career_id == career.id, Club.game_id == club.rival_team_id).first()
    if not rival or rival.id == club.id:
        return None
    f = CompetitionFixture
    matches = db.query(f).filter(f.career_id == career.id, or_(
        (f.home_club_id == club.id) & (f.away_club_id == rival.id),
        (f.home_club_id == rival.id) & (f.away_club_id == club.id))).order_by(f.date, f.time).all()
    record = dict(played=0, wins=0, draws=0, losses=0, goals_for=0, goals_against=0)
    for m in matches:
        if m.status is None:
            continue
        mine, theirs = (m.home_goals, m.away_goals) if m.home_club_id == club.id else (m.away_goals, m.home_goals)
        record["played"] += 1  # a shoot-out counts as a draw, as in the record books
        record["wins" if mine > theirs else "draws" if mine == theirs else "losses"] += 1
        record["goals_for"] += mine
        record["goals_against"] += theirs

    def standing(c):
        row = db.query(ClubSeasonStats, Season.year).join(Season, Season.id == ClubSeasonStats.season_id).filter(
            ClubSeasonStats.club_id == c.id, ClubSeasonStats.position.isnot(None)).order_by(Season.year.desc()).first()
        return (row[1], row[0].competition_id, row[0].position) if row else (None, None, None)

    ours, theirs = standing(club), standing(rival)
    same_table = ours[0] and ours[:2] == theirs[:2]
    return {
        "rival": rival, "record": record, "meetings": [m for m in reversed(matches) if m.status],
        "next": next((m for m in matches if m.status is None), None),
        "positions": (ours[2], theirs[2]) if same_table else None, "position_year": ours[0] if same_table else None,
    }
