"""Every transfer a career has on file: join dates from the save, fees from the user's own books."""

from collections import defaultdict
from dataclasses import dataclass

from sqlalchemy.orm import Session

from fc_universe.models import Career, Club, ManagerSeasonHistory, Player, PlayerMove, Season, Transfer
from fc_universe.parser.editions import edition_for
from fc_universe.services.trophies import fold

FREE_AGENTS = "free agents"
YOUTH_SQUAD = 112264  # the game's holding club for academy players


@dataclass
class Deal:
    player_id: int | None  # None: only the surname is known, from the user's season history
    name: str
    from_id: int | None
    to_id: int | None
    date: int | None  # yyyymmdd; None when only the season is known
    year: int
    type: str  # buy, loan, free, release, youth
    fee: float | None = None  # None: not disclosed
    overall: int = 0
    potential: int = 0
    birth_year: int = 0
    gender: int = 0


def season_of(date: int) -> int:
    return date // 10000 - (date % 10000 < 701)


def managed_clubs(db: Session, career: Career) -> dict[int, list[int]]:
    """{season year: club ids the user had that season, in order}."""
    base = edition_for(career.game_version).base_year
    out = defaultdict(list)
    for h in db.query(ManagerSeasonHistory).filter(ManagerSeasonHistory.career_id == career.id).order_by(
            ManagerSeasonHistory.season_number, ManagerSeasonHistory.id):
        if h.club_id and h.club_id not in out[base + (h.season_number or 1) - 1]:
            out[base + (h.season_number or 1) - 1].append(h.club_id)
    return out


def _collect(db: Session, career: Career) -> list[Deal]:
    base = edition_for(career.game_version).base_year
    start = base * 10000 + 701
    nowhere, national, youth = set(), set(), set()
    for cid, game_id, name, league in db.query(Club.id, Club.game_id, Club.name, Club.league).filter(Club.career_id == career.id):
        if (name or "").lower() == FREE_AGENTS:
            nowhere.add(cid)
        elif (league or "").startswith("International"):
            national.add(cid)
        elif game_id == YOUTH_SQUAD:
            youth.add(cid)
    nowhere |= national | youth  # a player with only a national team left is without a club

    columns = (Player.id, Player.known_name, Player.first_name, Player.last_name, Player.overall, Player.potential,
               Player.birth_year, Player.gender, Player.joined_on, Player.current_club_id, Player.previous_club_id,
               Player.loan_from_id)
    players = {p.id: p for p in db.query(*columns).filter(Player.career_id == career.id)}

    def deal(pid, old, new, date, year, kind, fee=None) -> Deal | None:
        p, graduate = players.get(pid), old in youth
        old, new = (None if c in nowhere else c for c in (old, new))
        if not p or old == new:
            return None
        if kind != "loan":
            kind = "release" if new is None else "youth" if graduate else "free" if old is None else "buy"
        name = p.known_name or f"{p.first_name or ''} {p.last_name or ''}".strip() or "Unknown player"
        return Deal(pid, name, old, new, date, year, kind, fee or None, p.overall or 0, p.potential or 0,
                    p.birth_year or 0, p.gender or 0)

    moves = [(m.player_id, m.from_club_id, m.to_club_id, m.joined_on) for m in db.query(PlayerMove).filter(
        PlayerMove.career_id == career.id)]
    moves += [(p.id, p.previous_club_id, p.loan_from_id or p.current_club_id, p.joined_on) for p in players.values()]
    out, seen = [], {}
    for pid, old, new, date in moves:
        # No club before: an academy graduate or a name new to the game, not a transfer
        if not date or date < start or not old or not new or (pid, new, date) in seen:
            continue
        d = deal(pid, old, new, date, season_of(date), "move")
        if d:
            out.append(d)
            seen[(pid, new, date)] = d

    known = defaultdict(list)
    for d in out:
        known[(d.player_id, d.to_id)].append(d)
    for t, year in db.query(Transfer, Season.year).join(Season, Season.id == Transfer.season_id).filter(
            Transfer.career_id == career.id):
        d = deal(t.player_id, t.from_club_id, t.to_club_id, None, year, t.type, t.fee)
        if not d:
            continue
        twin = next((k for k in known[(d.player_id, d.to_id)] if abs(k.year - year) <= 1 and k.type != "loan"), None)
        if twin and d.type != "loan":
            twin.fee = twin.fee or d.fee
        elif not any(k.type == d.type and k.year == year for k in known[(d.player_id, d.to_id)]):
            out.append(d)
            known[(d.player_id, d.to_id)].append(d)
    now = season_of(career.game_date) if career.game_date else base
    for p in players.values():
        if p.loan_from_id and p.current_club_id and p.loan_from_id != p.current_club_id \
                and not any(k.type == "loan" for k in known[(p.id, p.current_club_id)]):
            d = deal(p.id, p.loan_from_id, p.current_club_id, None, now, "loan")
            if d:
                out.append(d)

    # The manager's history keeps the biggest signing and sale of every season, with the surname alone
    for h in db.query(ManagerSeasonHistory).filter(ManagerSeasonHistory.career_id == career.id):
        year = base + (h.season_number or 1) - 1
        for name, fee, side in ((h.big_buy_player, h.big_buy_amount, "to_id"), (h.big_sell_player, h.big_sell_amount, "from_id")):
            if not name or not fee or not h.club_id:
                continue
            twins = [d for d in out if d.year == year and getattr(d, side) == h.club_id and fold(d.name).endswith(fold(name))]
            if twins:
                best = max(twins, key=lambda d: (d.fee or 0, d.overall))
                best.fee = best.fee or float(fee)
            else:
                out.append(Deal(None, name, None if side == "to_id" else h.club_id, h.club_id if side == "to_id" else None,
                                None, year, "buy", float(fee)))
    return out


_cache: dict[int, tuple] = {}


def career_deals(db: Session, career: Career) -> list[Deal]:
    """Kept until the career is synced again."""
    stamp = (career.updated_at, career.import_version)
    hit = _cache.get(career.id)
    if not hit or hit[0] != stamp:
        hit = (stamp, _collect(db, career))
        _cache[career.id] = hit
    return hit[1]


SORTS = {
    "fee": lambda d: (-(d.fee or 0), -d.overall),
    "newest": lambda d: (-d.year, -(d.date or 0), -(d.fee or 0)),
    "rating": lambda d: (-d.overall, -(d.fee or 0)),
    "potential": lambda d: (-d.potential, -d.overall),
    "youngest": lambda d: (-d.birth_year, -d.potential),
}
