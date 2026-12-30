"""Reader for the FC 27 career save container and the career data it moved out of tables.

File: ``FBCHUNKS`` header, a career-state chunk with an index of its blocks, then one zstd frame
(preceded by its u64 unpacked and u64 packed sizes) holding what FC 26 stored in the open: two
databases and the named career blocks.

``career_users``, ``career_managerhistory``, ``career_competitionprogress``, ``dcplayernames``
and ``editedplayernames`` are no longer tables. They are rebuilt here from the header and from
the ``mrhm`` and ``mpty`` blocks as rows in the FC 26 shape, so the importer reads one format.

``mvts`` holds last season's numbers for every player (FC 26 kept only each top 20)::

    01 01 01 <u32 players>
      01 <u32 playerid> 01 <u32 n> n x (01 <u64 packed line>) <u8 clubs> clubs x <u32 teamid>

    packed line, low bit first: compobjid 12, goals 9, assists 8, clean sheets 6, yellows 6,
    reds 6, rating x10 7, appearances 8, club index 2
"""

import logging
import re
import struct

logger = logging.getLogger(__name__)

ZSTD_MAGIC = b"\x28\xb5\x2f\xfd"
_TAG = re.compile(rb"\x04\x00\x00\x00[a-z]{4}")
_MAX_UNPACKED = 256 * 1024 * 1024


def find_frame(data: bytes) -> int:
    """Offset of the zstd frame, or -1 when the save isn't compressed (FC 26)."""
    pos = data.find(ZSTD_MAGIC, 0, 65536)
    if pos < 16:
        return -1
    unpacked, packed = struct.unpack_from("<QQ", data, pos - 16)
    return pos if 0 < unpacked <= _MAX_UNPACKED and 0 < packed <= len(data) - pos else -1


def unpack(data: bytes) -> bytes:
    """The save's payload: the unpacked zstd frame."""
    import zstandard

    pos = find_frame(data)
    unpacked, packed = struct.unpack_from("<QQ", data, pos - 16)
    payload = zstandard.ZstdDecompressor().decompress(data[pos:pos + packed], max_output_size=unpacked)
    if len(payload) != unpacked:
        raise ValueError(f"Save unpacked to {len(payload)} bytes, expected {unpacked}")
    return payload


def _block(payload: bytes, tag: str) -> bytes:
    start = payload.find(b"\x04\x00\x00\x00" + tag.encode())
    if start < 0:
        return b""
    nxt = _TAG.search(payload, start + 8)
    return payload[start + 8:nxt.start() if nxt else len(payload)]


def _string(b: bytes, p: int) -> tuple[str, int]:
    if b[p] != 1:
        raise ValueError(f"expected a string at {p}")
    (n,) = struct.unpack_from("<I", b, p + 1)
    if n > 256:
        raise ValueError(f"implausible string length {n} at {p}")
    return b[p + 5:p + 5 + n].decode("utf-8", errors="replace"), p + 5 + n


def read_player_stats(payload: bytes) -> list[dict]:
    """Last season's line for every player and competition. Raises ValueError on a bad layout."""
    start = payload.find(b"\x04\x00\x00\x00mvts")
    if start < 0:
        return []
    b, p = payload, start + 8
    if b[p:p + 3] != b"\x01\x01\x01":
        raise ValueError("unknown stats block")
    (players,) = struct.unpack_from("<I", b, p + 3)
    p += 7
    out = []
    for _ in range(players):
        if b[p] != 1 or b[p + 5] != 1:
            raise ValueError(f"bad player record at {p}")
        (pid,), (n,) = struct.unpack_from("<I", b, p + 1), struct.unpack_from("<I", b, p + 6)
        if n > 64:
            raise ValueError(f"implausible line count {n} at {p}")
        p += 10
        lines = []
        for _ in range(n):
            if b[p] != 1:
                raise ValueError(f"bad stat line at {p}")
            lines.append(struct.unpack_from("<Q", b, p + 1)[0])
            p += 9
        clubs = struct.unpack_from(f"<{b[p]}I", b, p + 1)
        p += 1 + 4 * len(clubs)
        for v in lines:
            club = v >> 62
            out.append({
                "player_id": pid,
                "comp_obj_id": v & 0xFFF,
                "team_id": clubs[club] if club < len(clubs) else None,
                "goals": v >> 12 & 0x1FF,
                "assists": v >> 21 & 0xFF,
                "clean_sheets": v >> 29 & 0x3F,
                "yellow_cards": v >> 35 & 0x3F,
                "red_cards": v >> 41 & 0x3F,
                "avg_rating": (v >> 47 & 0x7F) / 10 or None,
                "appearances": v >> 54 & 0xFF,
            })
    return out


def read_progress_and_history(payload: bytes, team_ids: set[int]) -> tuple[list[dict], list[dict]]:
    """(competition progress rows, manager history rows) from ``mrhm``, in FC 26 table codes."""
    b = _block(payload, "mrhm")

    def progress_at(p):
        if b[p] != 1:
            return None
        (n,) = struct.unpack_from("<I", b, p + 1)
        end = p + 5 + 20 * n
        if not 0 < n < 1000 or end + 5 > len(b):
            return None
        rows = []
        for q in range(p + 5, end, 20):
            team, comp, stage, season, _, won = struct.unpack_from("<IHhBbb", b, q + 1)
            if b[q] != 1 or team not in team_ids or not 0 < season < 100:
                return None
            rows.append({"mCXg": team, "OvfW": comp, "KPUK": stage, "vojK": season,
                         "SDel": 1 if won == -1 else 0,
                         "GFQY": b[q + 12:q + 20].split(b"\0", 1)[0].decode("ascii", "ignore")})
        return rows, end

    found = next((r for r in map(progress_at, range(max(0, len(b) - 10))) if r), None)
    if not found:
        return [], []
    progress, p = found
    history = []
    if b[p] != 1:
        return progress, history
    (n,) = struct.unpack_from("<I", b, p + 1)
    p += 5
    for _ in range(min(n, 200)):
        if b[p] != 1:
            raise ValueError(f"bad manager history record at {p}")
        # +6 is the board's league verdict and +10..14 the other objectives, not positions
        team, season, _, league = struct.unpack_from("<IBBH", b, p + 1)
        played, wins, draws, gf, ga, points, losses, position = struct.unpack_from("<BBBHHHBB", b, p + 14)
        buy, sell, cups, euro, titles = struct.unpack_from("<iiIII", b, p + 25)
        buy_name, p = _string(b, p + 49)
        sell_name, p = _string(b, p)
        history.append({
            "mCXg": team, "vojK": season, "zhaq": position, "aQrQ": league, "NJUU": played,
            "zjtP": wins, "EBvI": draws, "cxMK": losses, "EwYk": gf, "IoBz": ga, "Yyym": points,
            "XBwS": max(buy, 0), "tyaM": max(sell, 0), "XjNj": buy_name, "JkVn": sell_name,
            "uQOP": cups, "jpwC": euro, "npBO": titles,
        })
    return progress, history


def read_names(payload: bytes) -> tuple[list[dict], list[dict]]:
    """(edited player names, extra dictionary names) from ``mpty``, in FC 26 table codes."""
    b = _block(payload, "mpty")
    if not b:
        return [], []
    (n,) = struct.unpack_from("<I", b, 2)
    p = 6 + 6 * n
    (m,) = struct.unpack_from("<I", b, p + 1)
    p += 5
    edited = []
    for _ in range(m):
        (pid,) = struct.unpack_from("<I", b, p)
        p += 4
        names = []
        for _ in range(4):
            s, p = _string(b, p)
            names.append(s)
        edited.append({"ykFq": pid, "HdeP": names[0], "rREd": names[1], "kRfb": names[2], "xnfZ": names[3]})
    extra = []
    (m,) = struct.unpack_from("<I", b, p + 1)
    p += 5
    for _ in range(m):
        (name_id,) = struct.unpack_from("<I", b, p)
        name, p = _string(b, p + 4)
        extra.append({"FuiB": name_id, "vIys": name})
    return edited, extra


def manager_names(data: bytes) -> tuple[str, str]:
    """(first, last) name of the manager, from the uncompressed career header."""
    pos = data.find(b"Team FC", 1174, max(find_frame(data), 0))
    if pos < 0:
        return "", ""
    text = lambda o: data[pos + o:pos + o + 32].split(b"\0", 1)[0].decode("utf-8", "ignore").strip()  # noqa: E731
    return text(65), text(97)


def rebuild_tables(data: bytes, payload: bytes, tables: dict[str, list[dict]], club_id: int | None) -> None:
    """Add the career tables FC 27 dropped, so ``tables`` looks like an FC 26 save's."""
    teams = {t.get("mCXg") for t in tables.get("lyxL", [])}
    progress, history = [], []
    try:
        progress, history = read_progress_and_history(payload, teams)
    except (ValueError, IndexError, struct.error) as e:
        logger.warning(f"Manager history only partly readable: {e}")
    try:
        tables["nQVU"], tables["bneD"] = read_names(payload)
    except (ValueError, IndexError, struct.error) as e:
        logger.warning(f"Player names only partly readable: {e}")
    first, last = manager_names(data)
    league = next((s.get("aQrQ") for s in tables.get("qdZF", []) if s.get("mCXg") == club_id), None)
    tables["NgwF"], tables["zgrE"] = progress, history
    tables["mPrV"] = [{
        "HdeP": first, "rREd": last, "NTyS": club_id, "aQrQ": league,
        "CXJt": max((h["vojK"] for h in history), default=None),
    }]
