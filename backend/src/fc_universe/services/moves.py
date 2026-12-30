"""A player's path from club to club: real life first, then the moves made in the career."""

from sqlalchemy.orm import Session

from fc_universe.models import Career, PlayerMove, Season, Transfer
from fc_universe.parser.editions import edition_for
from fc_universe.services.honours import ClubFinder, club_key, real_data, real_entry


def real_moves(player, base_year: int, clubs: ClubFinder) -> list[dict]:
    """Moves from real life up to the summer the career starts, oldest first."""
    entry = real_entry(player)
    names, out, home = real_data()["strings"], [], None
    for start, end, ref, loan in entry[2] if entry else ():
        name = names[ref]
        if name.split()[-1] in ("B", "C", "II", "III", "2", "U21", "U23"):
            continue  # reserve sides aren't moves
        club = clubs(name, player.gender == 1)
        step = {"order": start * 10000 + 701, "date": None, "year": start, "until": end, "real": True, "fee": None,
                "type": "loan" if loan else "move" if home else "first",
                "from": home, "to": (club.id if club else None, name)}
        if not loan:
            if home and club_key(home[1]) == club_key(name):
                continue
            home = step["to"]
        if start <= base_year:
            out.append(step)
    return out


def career_moves(db: Session, career: Career, player) -> list[dict]:
    """Moves the save (or an earlier sync) knows, oldest first."""
    spells = [(m.joined_on, m.from_club_id, m.to_club_id) for m in db.query(PlayerMove).filter(
        PlayerMove.player_id == player.id)]
    if player.joined_on and player.current_club_id:
        spells.append((player.joined_on, player.previous_club_id, player.loan_from_id or player.current_club_id))
    deals = [(t, year) for t, year in db.query(Transfer, Season.year).outerjoin(
        Season, Season.id == Transfer.season_id).filter(Transfer.player_id == player.id).order_by(Transfer.id)]

    out = []
    for day, old, new in sorted(spells, key=lambda s: s[0] or 0):
        deal = next((d for d in reversed(deals) if d[0].to_club_id == new and d[0].from_club_id in (old, None)), None)
        if deal:
            deals.remove(deal)
        out.append({"order": day or 0, "date": day, "year": (day or 0) // 10000 or None, "until": None, "real": False,
                    "fee": (deal[0].fee or None) if deal else None, "type": deal[0].type if deal else "move",
                    "from": (old, None) if old else None, "to": (new, None)})
    for t, year in deals:  # seen between two syncs, before join dates were kept
        out.append({"order": (year or 0) * 10000 + 801, "date": None, "year": year, "until": None, "real": False,
                    "fee": t.fee or None, "type": t.type or "move",
                    "from": (t.from_club_id, None) if t.from_club_id else None, "to": (t.to_club_id, None)})
    if player.loan_from_id and player.loan_from_id != player.current_club_id:
        out = [m for m in out if not (m["type"] == "loan" and m["to"][0] == player.current_club_id)]
        out.append({"order": 99999999, "date": None, "year": None, "until": None, "real": False, "fee": None,
                    "type": "loan", "from": (player.loan_from_id, None), "to": (player.current_club_id, None)})
    return out


def career_path(db: Session, career: Career, player, clubs: ClubFinder) -> list[dict]:
    """Every known move, newest first, with real life filling in what came before the career."""
    from fc_universe.api.common import club_brief

    known = career_moves(db, career, player)
    base_year = edition_for(career.game_version).base_year
    real = real_moves(player, base_year, clubs)
    for move in known:
        twin = next((r for r in real if r["to"][0] and r["to"][0] == move["to"][0] and move["year"]
                     and abs(r["year"] - move["year"]) <= 1), None)
        if twin:
            real.remove(twin)
            move["from"] = move["from"] or twin["from"]
            if move["type"] == "move" and not move["from"]:
                move["type"] = "first"
    # A real move from the career's first summer only happened here if the save agrees: the player's
    # next move starts at that club
    left = min(known, key=lambda m: m["order"])["from"] if known else None
    real = [r for r in real if r["year"] < base_year or (left and r["to"][0] == left[0])]

    def side(club):
        if not club:
            return None, None
        found = clubs.by_id.get(club[0])
        return club_brief(found), found.name if found else club[1]

    out = []
    for m in sorted(real + known, key=lambda m: m["order"], reverse=True):
        old, old_name = side(m["from"])
        new, new_name = side(m["to"])
        day = m["date"]
        out.append({"date": f"{day // 10000}-{day // 100 % 100:02d}-{day % 100:02d}" if day else None,
                    "year": m["year"], "until": m["until"], "type": m["type"], "fee": m["fee"], "real": m["real"],
                    "from_club": old, "from_club_name": old_name, "to_club": new, "to_club_name": new_name})
    return out
