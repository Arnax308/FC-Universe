import struct
from datetime import datetime
from pathlib import Path

import pytest

from fc_universe.parser import fc27
from fc_universe.parser.editions import FC27, edition_for
from fc_universe.parser.fbchunks import RANGE_LOWS, FbChunksParser, header_state, range_lows_for
from fc_universe.services import career_admin
from fc_universe.services.competitions import known_cups, stale_holder
from fc_universe.services.import_service import season_year


def _tag(name: str) -> bytes:
    return b"\x04\x00\x00\x00" + name.encode()


def _s(text: str) -> bytes:
    raw = text.encode()
    return b"\x01" + struct.pack("<I", len(raw)) + raw


def _line(comp, goals=0, assists=0, cs=0, yellow=0, red=0, rating=0, apps=0, club=0) -> bytes:
    v = (comp | goals << 12 | assists << 21 | cs << 29 | yellow << 35 | red << 41
         | rating << 47 | apps << 54 | club << 62)
    return b"\x01" + struct.pack("<Q", v)


def _header(slot=b"Barca", manager=b"A. Rajurkar", club=5) -> bytearray:
    h = bytearray(512)
    h[:8] = b"FBCHUNKS"
    h[0x12:0x12 + len(slot)] = slot
    h[0xFA:0xFA + len(manager)] = manager
    h[115:119] = struct.pack("<I", club)
    h[135:138] = bytes((7, 9, 31))
    return h


def test_every_players_stats_are_unpacked_including_two_clubs():
    body = b"\x01\x01\x01" + struct.pack("<I", 2)
    body += b"\x01" + struct.pack("<I", 260592) + b"\x01" + struct.pack("<I", 1)
    body += _line(818, goals=10, assists=2, cs=1, yellow=3, red=1, rating=71, apps=19)
    body += b"\x01" + struct.pack("<I", 5)
    body += b"\x01" + struct.pack("<I", 271573) + b"\x01" + struct.pack("<I", 2)
    body += _line(818, apps=18) + _line(818, assists=1, apps=12, club=1)
    body += b"\x02" + struct.pack("<II", 7, 5)
    rows = fc27.read_player_stats(b"junk" + _tag("mvts") + body + _tag("mdgl"))
    assert rows[0] == {"player_id": 260592, "comp_obj_id": 818, "team_id": 5, "goals": 10, "assists": 2,
                       "clean_sheets": 1, "yellow_cards": 3, "red_cards": 1, "avg_rating": 7.1, "appearances": 19}
    assert [(r["team_id"], r["appearances"]) for r in rows[1:]] == [(7, 18), (5, 12)]
    with pytest.raises(ValueError):
        fc27.read_player_stats(_tag("mvts") + b"\x01\x01\x01" + struct.pack("<I", 1) + b"\x09" * 40)


def test_progress_and_manager_history_become_fc26_rows():
    row = lambda team, comp, stage, season, won, short: (  # noqa: E731
        b"\x01" + struct.pack("<IHhBbb", team, comp, stage, season, 2, won) + short.ljust(8, b"\0"))
    body = b"\x01\x01" + bytes(90) + b"\x01" + struct.pack("<I", 2)
    body += row(22, 950, 1014, 2, -1, b"C206") + row(22, 135, 232, 3, 0, b"C223")
    body += b"\x01" + struct.pack("<I", 1)
    body += b"\x01" + struct.pack("<IBBH", 22, 2, 1, 19) + bytes((0, 2, 7, 255, 5))
    body += struct.pack("<BBBHHHBB", 25, 17, 5, 71, 42, 56, 3, 3)
    body += struct.pack("<iiIII", 27_549_300, 6_600_000, 1, 0, 0) + struct.pack("<I", 44) + _s("Tzolis") + _s("Bensebaini")
    progress, history = fc27.read_progress_and_history(_tag("mrhm") + body + _tag("mham"), {22})
    assert [(p["OvfW"], p["GFQY"], p["vojK"], p["SDel"]) for p in progress] == [(950, "C206", 2, 1), (135, "C223", 3, 0)]
    h = history[0]
    assert (h["mCXg"], h["vojK"], h["aQrQ"], h["zhaq"]) == (22, 2, 19, 3)
    assert (h["NJUU"], h["zjtP"], h["EBvI"], h["cxMK"], h["Yyym"]) == (25, 17, 5, 3, 56)
    assert (h["XjNj"], h["JkVn"], h["uQOP"], h["npBO"]) == ("Tzolis", "Bensebaini", 1, 0)


def test_names_block_gives_academy_players_and_extra_names():
    body = b"\x01\x01" + struct.pack("<I", 1) + bytes(6)
    body += b"\x01" + struct.pack("<I", 1) + struct.pack("<I", 460010) + _s("Kilian") + _s("Sommer") + _s("Sommer") + _s("")
    body += b"\x01" + struct.pack("<I", 1) + struct.pack("<I", 46000) + _s("Tugay")
    edited, extra = fc27.read_names(_tag("mpty") + body + _tag("mtsh"))
    assert (edited[0]["ykFq"], edited[0]["HdeP"], edited[0]["rREd"]) == (460010, "Kilian", "Sommer")
    assert extra == [{"FuiB": 46000, "vIys": "Tugay"}]


def test_compressed_save_is_detected_and_identified_as_fc27(tmp_path):
    zstandard = pytest.importorskip("zstandard")
    payload = b"career data " * 100
    packed = zstandard.ZstdCompressor().compress(payload)
    head = bytes(_header())
    new, old = tmp_path / "CmMgrL20261228153907748", tmp_path / "CmMgrC20261107004349379"
    data = head + bytes(2200) + struct.pack("<QQ", len(payload), len(packed)) + packed + bytes(50)
    new.write_bytes(data)
    old.write_bytes(head + bytes(3000))
    assert fc27.unpack(data) == payload
    a, b = FbChunksParser().read_header(new), FbChunksParser().read_header(old)
    assert (a.game_version, a.save_identifier) == ("FC 27", "fc27:barca:a-rajurkar")
    assert (b.game_version, b.save_identifier) == ("FC 26", "cm:barca:a-rajurkar")
    assert header_state(head) == (5, 20310907)


def test_fc27_ids_use_their_own_offsets_without_touching_fc26():
    lows = range_lows_for(FC27)
    assert (lows["lyxL"]["mCXg"], lows["qdZF"]["aQrQ"], lows["CZUM"]["ykFq"], lows["Knen"]["mCXg"]) == (-1, -1, -1, -1)
    assert RANGE_LOWS["lyxL"]["mCXg"] == 1 and RANGE_LOWS["CZUM"].get("ykFq", 0) == 0


def test_seasons_and_competitions_differ_per_game():
    assert season_year(6, edition_for("FC 27").base_year) == 2031
    assert season_year(6, edition_for(None).base_year) == 2030
    assert known_cups("fc26")[511][0] == "FA Community Shield" and known_cups("fc27")[511][0] == "FA Cup"
    assert (stale_holder(980, "fc26"), stale_holder(980, "fc27")) == (1343, 1362)


def test_both_kinds_of_career_save_are_found(tmp_path):
    for n in ("CmMgrC1", "CmMgrL2", "CmPlr3", "Settings4", "CmMgrC1.bak"):
        (tmp_path / n).write_bytes(b"x")
    assert {f.name for f in career_admin.save_files([tmp_path, tmp_path / "missing"])} == {"CmMgrC1", "CmMgrL2"}


def test_one_games_empty_folder_never_removes_its_careers(monkeypatch):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from fc_universe.database import Base
    from fc_universe.models import Career

    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    f26, f27 = Path("C:/none/26"), Path("C:/none/27")
    for name, version, folder, keep in (("Old", "FC 26", f26, False), ("Gone", "FC 27", f27, False), ("Kept", "FC 27", f27, True), ("Untracked", "FC 27", f27, False)):
        db.add(Career(name=name, save_identifier=name, game_version=version, manager_name="M", is_preserved=keep, is_tracked=name != "Untracked",
                      save_file_path=str(folder / name), updated_at=datetime(2026, 1, 1)))
    db.commit()
    assert career_admin.prune_missing(db, {}, set()) == []
    assert career_admin.prune_missing(db, {}, {f27}) == ["Gone"]  # FC 26 uninstalled: "Old" stays
    assert {c.name for c in db.query(Career)} == {"Old", "Kept", "Untracked"}
