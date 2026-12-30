"""The competition engine: this season's fixtures, results and tables for every simulated competition.

FC 26 and FC 27 serialize the engine the same way, as tables of fixed-size records that start
with 01 and end with ff (FC 26 also writes a section name *after* each table). Three matter::

    competition tree, 49 bytes
        01 <u16 id> <u16 id> <u8 level> <i16 parent> <char[7] code> <char[32] name> .. ff
        level 3 is a competition (code C<asset id>), 4 a stage (S1, "FCE_Quarter_Finals"), 5 a group
    fixtures, 22 bytes
        01 <u16 id> <u16 competition or stage> <u8 matchday> <u32 yyyymmdd> <u16 hhmm>
           <u16 home entry> <i8 goals> <i8 shoot-out> <u16 away entry> <i8 goals> <i8 shoot-out>
           <u8 status: 0 to play, 1 full time, 2 after extra time, 3 penalties> ff
    entries (a team's row in a group), 23 bytes
        01 <u16 id> <u16 group> <i32 teamid> <u8 seed> <u8 x5 home W D L GF GA>
           <u8 x5 away W D L GF GA> <u8 points> <u8> ff

The engine only knows the season being played and starts over when the next one begins.
"""

import logging
import re
import struct
from collections import defaultdict

logger = logging.getLogger(__name__)

TREE, FIXTURE, ENTRY = 49, 22, 23
_ANCHOR = b"TrophyName_Abbr15_"
STATUS = {1: "FT", 2: "AET", 3: "PEN"}


def _table(b: bytes, size: int, start: int, stop: int, minimum: int) -> list[bytes]:
    """The used records of the first table with ``minimum`` slots of ``size`` bytes (an unused
    slot ends with 00 instead of ff)."""
    p = b.find(b"\x01", start, stop)
    while p >= 0:
        q = p
        while q + size <= len(b) and b[q] == 1 and b[q + size - 1] in (0, 0xFF):
            q += size
        if q - p >= size * minimum:
            return [b[i:i + size] for i in range(p, q, size) if b[i + size - 1] == 0xFF]
        p = b.find(b"\x01", p + 1, stop)
    return []


def _text(raw: bytes) -> str:
    return raw.split(b"\0", 1)[0].decode("latin-1")


def stage_label(name: str, code: str) -> str:
    """"FCE_Quarter_Finals" -> "Quarter-finals"."""
    text = re.sub(r"[_\s]+", " ", name.removeprefix("FCE_")).strip()
    if not text:
        return f"Stage {code[1:]}" if code[1:].isdigit() else code
    known = {
        "quarter finals": "Quarter-finals", "semi finals": "Semi-finals", "semi-finals": "Semi-finals",
        "round of 16": "Round of 16", "round of 32": "Round of 32", "league stage": "League phase",
        "knockout playoff": "Knockout play-offs", "third place": "Third-place play-off",
    }
    return known.get(text.lower(), text[:1].upper() + text[1:].lower())


def read_competitions(payload: bytes) -> dict:
    """{"competitions": {id: asset}, "fixtures": [...], "tables": [...]}; empty when unreadable."""
    empty = {"competitions": {}, "fixtures": [], "tables": []}
    anchor = payload.find(_ANCHOR)
    while anchor >= 0 and not (payload[anchor - 15] == 1 and payload[anchor - 15 + TREE - 1] == 0xFF
                               and payload[anchor - 15 + TREE] == 1):
        anchor = payload.find(_ANCHOR, anchor + 1)  # other lists name competitions too
    if anchor < 15:
        return empty
    start = anchor - 15
    while start >= TREE and payload[start - TREE] == 1 and payload[start - 1] == 0xFF:
        start -= TREE
    b = payload[start:start + 700_000]  # the rest of the engine is team form we don't use
    tree = {}
    records = _table(b, TREE, 0, 1, 1)
    for r in records:
        node, _, level, parent = struct.unpack_from("<HHBh", r, 1)
        tree[node] = (level, parent, _text(r[8:15]), _text(r[15:47]))
    after = TREE * len(records)
    fixtures = _table(b, FIXTURE, after, after + 80_000, 100)
    entries = _table(b, ENTRY, after + 200_000, len(b), 1000)
    if not tree or not entries:
        logger.warning("Competition engine not found in this save")
        return empty

    def place(group: int):
        """(competition id, asset, stage id, stage label, group code) above a group."""
        stage = None
        node, code = group, tree.get(group, (0, 0, "", ""))[2]
        for _ in range(8):
            if node not in tree:
                return None
            level, parent, node_code, name = tree[node]
            if level == 4:
                stage = (node, stage_label(name, node_code))
            if level == 3:
                if not stage or not node_code[1:].isdigit():
                    return None
                return node, int(node_code[1:]), stage[0], stage[1], code
            node = parent
        return None

    rows, places = {}, {}
    for r in entries:
        entry, group, team, _, *stats = struct.unpack_from("<HHi13B", r, 1)
        if team <= 0:
            continue
        if group not in places:
            places[group] = place(group)
        if places[group]:
            rows[entry] = (group, team, stats)

    out, used = [], defaultdict(set)
    for r in fixtures:
        num, _, matchday, date, time, home, hg, hp, away, ag, ap, status = struct.unpack_from("<HHBIHHbbHbbB", r, 1)
        if home not in rows or away not in rows or not 20000101 <= date <= 21001231 or status > 3:
            continue
        group, home_team, _ = rows[home]
        comp, asset, stage, label, code = places[group]
        used[group].update((home, away))
        played = status > 0
        out.append({
            "num": num, "comp_obj_id": comp, "asset": asset, "stage_id": stage, "stage": label, "group": code,
            "matchday": matchday, "date": date, "time": time,
            "home_team_id": home_team, "away_team_id": rows[away][1],
            "home_goals": hg if played else None, "away_goals": ag if played else None,
            "home_pens": hp if status == 3 else None, "away_pens": ap if status == 3 else None,
            "status": STATUS.get(status),
        })

    tables = []
    members = defaultdict(list)
    for entry, (group, team, stats) in rows.items():
        members[group].append((team, stats))
    for group, teams in members.items():
        if len(teams) < 4 or not used.get(group):
            continue  # knockout ties and draw pots
        comp, asset, stage, label, code = places[group]
        for team, (hw, hd, hl, hgf, hga, aw, ad, al, agf, aga, points, _) in teams:
            tables.append({
                "comp_obj_id": comp, "asset": asset, "stage_id": stage, "stage": label, "group": code,
                "team_id": team, "wins": hw + aw, "draws": hd + ad, "losses": hl + al,
                "goals_for": hgf + agf, "goals_against": hga + aga, "points": points,
            })
    return {"competitions": {n: int(v[2][1:]) for n, v in tree.items() if v[0] == 3 and v[2][1:].isdigit()},
            "fixtures": out, "tables": tables}
