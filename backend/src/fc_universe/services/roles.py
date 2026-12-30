"""Player roles (FC IQ) and how familiar a player is with them.

A player has up to five role slots. Ids 1-49 mean Role+, the same id plus 100 Role++. FC 26 and
FC 27 share the ids; the names were pinned down from the positions and best-known players of each.
"""

ROLE_SLOTS = ("FYhg", "ERce", "HSMQ", "hGZL", "yNVZ")
PLUS_PLUS = 100

_WIDE = ("Winger", "Wide Midfielder", "Wide Playmaker", "Inside Forward")
_FULLBACK = ("Fullback", "Falseback", "Wingback", "Attacking Wingback")
_GROUPS = (
    ("GK", 1, ("Goalkeeper", "Sweeper Keeper")),
    ("RB", 3, _FULLBACK),
    ("LB", 7, _FULLBACK),
    ("CB", 11, ("Defender", "Stopper", "Ball-Playing Defender")),
    ("CDM", 14, ("Holding", "Centre-Half", "Deep-Lying Playmaker", "Wide Half")),
    ("CM", 18, ("Box-to-Box", "Holding", "Deep-Lying Playmaker", "Playmaker", "Half-Winger")),
    ("RM", 23, _WIDE),
    ("LM", 27, _WIDE),
    ("CAM", 31, ("Playmaker", "Shadow Striker", "Half-Winger", "Classic 10")),
    ("RW", 35, ("Winger", "Inside Forward", "Wide Playmaker")),
    ("LW", 38, ("Winger", "Inside Forward", "Wide Playmaker")),
    ("ST", 41, ("Advanced Forward", "Poacher", "False 9", "Target Forward")),
    ("GK", 45, ("Ball-Playing Keeper",)),
    ("RB", 46, ("Inverted Wingback",)),
    ("LB", 47, ("Inverted Wingback",)),
    ("CB", 48, ("Wide Back",)),
    ("CDM", 49, ("Box Crasher",)),
)
ROLES: dict[int, tuple[str, str]] = {
    first + i: (position, name) for position, first, names in _GROUPS for i, name in enumerate(names)
}


def pack_roles(row: dict) -> str | None:
    """A player's role ids as ",141,43,", so one role can be found with LIKE."""
    ids = [row.get(slot) for slot in ROLE_SLOTS]
    ids = [str(i) for i in dict.fromkeys(ids) if i]
    return f",{','.join(ids)}," if ids else None


def role_dict(role_id: int) -> dict:
    position, name = ROLES.get(role_id % PLUS_PLUS, (None, f"Role {role_id % PLUS_PLUS}"))
    return {"id": role_id, "position": position, "name": name, "level": "++" if role_id > PLUS_PLUS else "+"}


def unpack_roles(packed: str | None) -> list[dict]:
    """Best first: Role++ before Role+."""
    ids = [int(i) for i in (packed or "").split(",") if i]
    return [role_dict(i) for i in sorted(ids, key=lambda i: i < PLUS_PLUS)]
