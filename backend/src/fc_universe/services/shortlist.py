"""The scouting shortlist: how each starred player has changed since."""

from sqlalchemy.orm import Session

from fc_universe.models import Career, Player, ShortlistEntry
from fc_universe.services.honours import Honour, career_honours


def _state(player: Player, date: int | None) -> dict:
    return {"date": date, "overall": player.overall, "potential": player.potential, "club_id": player.current_club_id}


def _key(h: Honour) -> str:
    """The same after a competition is renamed."""
    return f"{h.competition_id or h.title}|{h.club_id}|{h.season}"


def add(db: Session, career: Career, player: Player, season_year: int | None) -> ShortlistEntry:
    entry = db.query(ShortlistEntry).filter(
        ShortlistEntry.career_id == career.id, ShortlistEntry.player_id == player.id).first()
    if not entry:
        won = career_honours(db, career).players.get(player.id, [])
        entry = ShortlistEntry(career_id=career.id, player_id=player.id, history=[_state(player, career.game_date)],
                               honours=[_key(h) for h in won], season_year=season_year)
        db.add(entry)
    entry.is_active = True
    db.commit()
    return entry


def record_changes(db: Session, career: Career) -> None:
    """After a sync: note every starred player whose rating or club is no longer the last one kept."""
    db.query(ShortlistEntry).filter(ShortlistEntry.career_id == career.id, ~ShortlistEntry.is_active).delete()
    for entry, player in db.query(ShortlistEntry, Player).join(Player, Player.id == ShortlistEntry.player_id).filter(
            ShortlistEntry.career_id == career.id):
        now = _state(player, career.game_date)
        if {**entry.history[-1], "date": None} != {**now, "date": None}:
            entry.history = [*entry.history, now]


def won_since(entry: ShortlistEntry, honours: list[Honour]) -> list[Honour]:
    before = set(entry.honours)
    return [h for h in honours if _key(h) not in before]
