import struct
from types import SimpleNamespace as NS

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from fc_universe.database import Base
from fc_universe.models import Career
from fc_universe.parser.compengine import read_competitions, stage_label
from fc_universe.services import career_admin
from fc_universe.services.fixtures import campaign_verdict, rank


def _node(i, level, parent, code, name=""):
    return (b"\x01" + struct.pack("<HHBh", i, i, level, parent) + code.encode().ljust(7, b"\0")
            + name.encode().ljust(33, b"\0") + b"\xff")


def _entry(i, group, team, home=(0,) * 5, away=(0,) * 5, points=0):
    return b"\x01" + struct.pack("<HHi13B", i, group, team, 0, *home, *away, points, 0) + b"\xff"


def _match(i, home, away, score=(-1, -1), pens=(-1, -1), status=0, date=20310911):
    return (b"\x01" + struct.pack("<HHBIHHbbHbbB", i, 135, 1, date, 2000, home, score[0], pens[0], away, score[1],
                                  pens[1], status) + b"\xff")


EMPTY_MATCH = b"\x01" + bytes(20) + b"\x00"


def _engine() -> bytes:
    tree = [_node(i, 0, -1, "X", "TrophyName_Abbr15_1" if i == 0 else "") for i in range(1)]
    tree += [_node(135, 3, 0, "C223", "TrophyName_Abbr15_223"), _node(136, 4, 135, "S1", "FCE_League_Stage"),
             _node(137, 5, 136, "G1"), _node(140, 4, 135, "S2", "FCE_Quarter_Finals"), _node(141, 5, 140, "G1")]
    matches = [EMPTY_MATCH] * 120  # unused slots come first and between
    matches += [_match(1, 1, 2, (3, 1), status=1, date=20310901), EMPTY_MATCH, _match(2, 3, 4),
                _match(3, 5, 6, (1, 1), (4, 2), status=3, date=20320301)]
    entries = [_entry(1, 137, 5, home=(1, 0, 0, 3, 1), points=3), _entry(2, 137, 9, away=(0, 0, 1, 1, 3)),
               _entry(3, 137, 21), _entry(4, 137, 241), _entry(5, 141, 5), _entry(6, 141, 21)]
    entries += [_entry(i, 137, -1) for i in range(7, 1200)]
    head = b"".join(tree)
    body = head + bytes(50) + b"".join(matches)
    return b"TrophyName_Abbr15_9 elsewhere" + bytes(40) + body.ljust(len(head) + 200_100, b"\0") + b"".join(entries) + bytes(99)


def test_fixtures_results_and_tables_are_read():
    e = read_competitions(_engine())
    assert e["competitions"] == {135: 223}
    first, second, third = e["fixtures"]
    assert (first["home_team_id"], first["home_goals"], first["away_goals"], first["away_team_id"]) == (5, 3, 1, 9)
    assert (first["stage"], first["status"], first["date"], first["asset"]) == ("League phase", "FT", 20310901, 223)
    assert (second["status"], second["home_goals"]) == (None, None)
    assert (third["stage"], third["status"], third["home_pens"], third["away_pens"]) == ("Quarter-finals", "PEN", 4, 2)
    assert {t["team_id"]: (t["wins"], t["losses"], t["goals_for"], t["points"]) for t in e["tables"]} == {
        5: (1, 0, 3, 3), 9: (0, 1, 1, 0), 21: (0, 0, 0, 0), 241: (0, 0, 0, 0)}  # the knockout tie is no table
    assert read_competitions(b"nothing here")["fixtures"] == []


def test_labels_and_table_order():
    assert [stage_label(n, "S3") for n in ("FCE_Round_of_16", "FCE_Knockout_Playoff", "")] == [
        "Round of 16", "Knockout play-offs", "Stage 3"]
    row = lambda n, p, gf, ga: {"n": n, "points": p, "goals_for": gf, "goals_against": ga, "wins": 1}  # noqa: E731
    assert [r["n"] for r in rank([row("a", 4, 5, 4), row("b", 6, 1, 1), row("c", 4, 8, 5)])] == ["b", "c", "a"]


def _f(stage, stage_id, home, away, hg=None, ag=None, status="FT", pens=(None, None)):
    return NS(stage=stage, stage_id=stage_id, home_club_id=home, away_club_id=away, home_goals=hg, away_goals=ag,
              status=status if hg is not None else None, home_pens=pens[0], away_pens=pens[1])


@pytest.mark.parametrize("matches,table,expected", [
    ([_f("League phase", 1, 7, 2)], None, ("Starts in the league phase", "in")),
    ([_f("League phase", 1, 7, 2, 1, 0), _f("League phase", 1, 3, 7)], (5, 36), ("5th in the league phase so far", "in")),
    ([_f("League phase", 1, 7, 2, 1, 0)], (1, 36), ("1st in the league phase, straight to the last 16", "in")),
    ([_f("League phase", 1, 7, 2, 1, 0)], (22, 36), ("22nd in the league phase, into the play-offs", "in")),
    ([_f("League phase", 1, 7, 2, 0, 1)], (30, 36), ("Out: 30th in the league phase", "out")),
    # 1-0 at home, 1-3 away: beaten on aggregate although the last leg alone doesn't show the margin
    ([_f("Quarter-finals", 5, 7, 2, 1, 0), _f("Quarter-finals", 5, 2, 7, 3, 1)], None, ("Knocked out in the quarter-finals", "out")),
    ([_f("Quarter-finals", 5, 7, 2, 2, 0), _f("Quarter-finals", 5, 2, 7, 1, 0)], None, ("Won in the quarter-finals", "in")),
    ([_f("Final", 9, 2, 7, 1, 1, "PEN", (3, 5))], None, ("Winners", "won")),
    ([_f("Final", 9, 2, 7, 1, 1, "PEN", (5, 3))], None, ("Runners-up", "out")),
])
def test_how_a_european_campaign_reads(matches, table, expected):
    assert campaign_verdict(matches, 7, table, False) == expected


def test_untracked_save_is_followed_but_never_decoded(monkeypatch, tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'db.sqlite'}")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)
    new = tmp_path / "CmMgrC2"
    header = bytearray(3000)
    header[:8] = b"FBCHUNKS"
    header[0x12:0x15], header[0xFA:0xFE] = b"Fun", b"A. R"
    new.write_bytes(bytes(header))
    db = session()
    db.add(Career(name="Fun", save_identifier="cm:fun:a-r", is_tracked=False, save_file_path=str(tmp_path / "CmMgrC1")))
    db.commit()

    from fc_universe.parser.fbchunks import FbChunksParser
    decoded = []
    monkeypatch.setattr(FbChunksParser, "parse", lambda self, path: decoded.append(path))
    monkeypatch.setattr(career_admin, "save_files", lambda: [new])
    result = career_admin.sync_save_folder(session)
    assert decoded == [] and result == {"synced": [], "failed": [], "removed": []}
    db.expire_all()
    career = db.query(Career).one()
    assert career.save_file_path == str(new)  # EA re-saved it under a new name: still its career

    career.is_tracked = True
    db.commit()
    career_admin.sync_save_folder(session)
    assert decoded == [new]
