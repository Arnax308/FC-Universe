"""Backups: every career in one file, and bringing careers back from such a file.

A backup is a zip with a copy of the database in it. Restoring copies the chosen careers out of it
into the live database, next to whatever is there, so a backup never undoes newer careers.
"""

import json
import logging
import shutil
import sqlite3
import zipfile
from datetime import datetime
from pathlib import Path

from sqlalchemy import Connection, Engine, func, select, text
from sqlalchemy.orm import Session

from fc_universe.database import Base
from fc_universe.models import Career, ShortlistEntry, TimelineEvent
from fc_universe.services.career_admin import delete_career, save_exists

logger = logging.getLogger(__name__)

DATABASE, ABOUT = "universe.db", "about.json"
MOST_BYTES = 8 * 1024**3  # nobody has that many careers: a file claiming more is not a backup


class NotABackup(ValueError):
    """The file isn't one of ours, or it is damaged."""


def write_backup(engine: Engine, folder: Path) -> Path:
    """Pack every career into one file in ``folder``."""
    copy, packed = folder / DATABASE, folder / "backup.fcuniverse"
    with engine.connect() as conn:
        conn.exec_driver_sql("VACUUM INTO ?", (str(copy),))  # a whole copy, even while a save is being synced
    with zipfile.ZipFile(packed, "w", zipfile.ZIP_DEFLATED, compresslevel=5) as z:
        z.writestr(ABOUT, json.dumps({"app": "FC Universe", "created_at": datetime.now().isoformat(timespec="seconds")}))
        z.write(copy, DATABASE)
    copy.unlink()
    return packed


def unpack_backup(packed: Path, target: Path) -> str | None:
    """Take the database out of a backup. Returns when the backup was made."""
    try:
        with zipfile.ZipFile(packed) as z:
            about = json.loads(z.read(ABOUT))
            if about.get("app") != "FC Universe" or z.getinfo(DATABASE).file_size > MOST_BYTES:
                raise NotABackup
            with z.open(DATABASE) as src, open(target, "wb") as dst:
                shutil.copyfileobj(src, dst, 1024 * 1024)
        with sqlite3.connect(target) as db:
            db.execute("SELECT id, save_identifier, game_date, updated_at FROM careers").fetchone()
        db.close()
    except (zipfile.BadZipFile, KeyError, ValueError, EOFError, sqlite3.DatabaseError) as e:
        target.unlink(missing_ok=True)
        raise NotABackup("That file isn’t an FC Universe backup, or it is damaged.") from e
    return about.get("created_at")


def careers_in(backup: Path, db: Session) -> list[dict]:
    """The careers in an unpacked backup, and how each compares with the one in the app."""
    live = {c.save_identifier: c for c in db.query(Career)}
    src = sqlite3.connect(backup)
    src.row_factory = sqlite3.Row
    try:
        rows = src.execute("""
            SELECT c.id, c.name, c.manager_name, COALESCE(k.name, c.team_name) AS team_name, c.team_id, c.game_version, c.save_identifier, c.game_date,
                   c.updated_at, (SELECT COUNT(*) FROM seasons s WHERE s.career_id = c.id) AS seasons,
                   k.color_primary, k.color_secondary, k.color_tertiary
            FROM careers c LEFT JOIN clubs k ON k.career_id = c.id AND k.game_id = c.team_id
            ORDER BY c.updated_at DESC""").fetchall()
    finally:
        src.close()
    out = []
    for r in rows:
        here = live.get(r["save_identifier"])
        # How far the career had got decides, and the day it was synced when that's the same
        then = (r["game_date"] or 0, str(r["updated_at"] or "")[:19])
        now = here and (here.game_date or 0, str(here.updated_at or "")[:19])
        out.append({
            "id": r["id"], "name": r["name"], "manager_name": r["manager_name"], "game_version": r["game_version"],
            "game_date": r["game_date"], "seasons": r["seasons"],
            "state": "missing" if not here else "same" if now == then else "newer" if then > now else "older",
            "live_id": here.id if here else None, "live_game_date": here.game_date if here else None,
            "team": {"game_id": r["team_id"], "name": r["team_name"], **{k: r[k] for k in (
                "color_primary", "color_secondary", "color_tertiary")}},
        })
    return out


def _belongs(table) -> str:
    """SQL for "this row of the backup is part of one of the chosen careers"."""
    if "career_id" in table.c:
        return "career_id IN (SELECT id FROM chosen)"
    # Rows without a career of their own follow their player, club or competition
    parent = next(fk for c in table.c if not c.nullable for fk in c.foreign_keys if "career_id" in fk.column.table.c)
    return (f'"{parent.parent.name}" IN (SELECT id FROM bak."{parent.column.table.name}" '
            f"WHERE career_id IN (SELECT id FROM chosen))")


def restore_careers(engine: Engine, backup: Path, career_ids: list[int]) -> list[dict]:
    """Copy careers out of an unpacked backup. One that is in the app already is replaced.

    All or nothing: when anything goes wrong the app keeps exactly what it had.
    """
    with engine.connect() as conn:
        conn.exec_driver_sql("ATTACH DATABASE ? AS bak", (str(backup),))
        conn.exec_driver_sql("CREATE TEMP TABLE IF NOT EXISTS chosen (id INTEGER PRIMARY KEY)")
        conn.exec_driver_sql("DELETE FROM chosen")
        conn.commit()
        try:
            restored = _restore(conn, career_ids)
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.exec_driver_sql("DROP TABLE IF EXISTS temp.chosen")
            conn.commit()
            conn.exec_driver_sql("DETACH DATABASE bak")
    logger.info("Restored from backup: %s", ", ".join(c["name"] for c in restored))
    return restored


def _restore(conn: Connection, career_ids: list[int]) -> list[dict]:
    conn.execute(text("INSERT INTO chosen SELECT id FROM bak.careers WHERE id = :id"), [{"id": i} for i in set(career_ids)])
    tables = Base.metadata.sorted_tables  # parents before their children
    # Every id moves up past the highest one in use, so nothing can clash and links stay intact.
    # Measured before anything is deleted: a restored career never takes over an old one's id.
    shift = max(conn.execute(select(func.coalesce(func.max(t.c.id), 0))).scalar() for t in tables if "id" in t.c)

    db = Session(bind=conn, join_transaction_mode="rollback_only")
    chosen = db.execute(text("SELECT id, save_identifier FROM bak.careers WHERE id IN (SELECT id FROM chosen)")).all()
    replaced = {}
    for _, identifier in chosen:
        for career in db.query(Career).filter(Career.save_identifier == identifier).all():
            replaced[identifier] = career.id
            delete_career(db, career)
    db.flush()

    for t in tables:
        there = {row[1] for row in conn.exec_driver_sql(f'PRAGMA bak.table_info("{t.name}")')}
        columns = [c for c in t.c if c.name in there]  # an older backup can lack newer columns, or whole tables
        if not columns:
            continue
        moved = [f'"{c.name}" + {shift}' if c.foreign_keys or c.name == "id" else f'"{c.name}"' for c in columns]
        where = "id IN (SELECT id FROM chosen)" if t.name == "careers" else _belongs(t)
        conn.exec_driver_sql(f'INSERT INTO main."{t.name}" ({", ".join(f"{chr(34)}{c.name}{chr(34)}" for c in columns)}) '
                             f'SELECT {", ".join(moved)} FROM bak."{t.name}" WHERE {where}')

    ids = [old + shift for old, _ in chosen]
    _move_hidden_ids(db, ids, shift)
    out = []
    for (_, identifier), cid in zip(chosen, ids):
        career = db.get(Career, cid)
        if not save_exists(career) and not career.is_preserved:
            # Its save is gone: unless it is kept, the next sync would clear it away again
            db.query(Career).filter(Career.id == cid).update({"is_preserved": True, "updated_at": career.updated_at})
        out.append({"id": cid, "name": career.name, "replaced": replaced.get(identifier)})
    db.commit()
    db.close()
    return out


def _move_hidden_ids(db: Session, career_ids: list[int], shift: int) -> None:
    """Ids that sit inside texts and lists, where the database doesn't see them as links."""
    for e in db.query(TimelineEvent).filter(TimelineEvent.career_id.in_(career_ids), TimelineEvent.event_key.like("transfer:%")):
        kind, player, *clubs, year = e.event_key.split(":")  # transfer:<game id>:<from>:<to>:<year>
        e.event_key = ":".join([kind, player, *(str(int(c) + shift) if c.isdigit() else c for c in clubs), year])

    def key(k: str) -> str:  # <competition id or title>|<club id>|<season>
        return "|".join(str(int(p) + shift) if p.isdigit() and i < 2 else p for i, p in enumerate(k.split("|")))

    for entry in db.query(ShortlistEntry).filter(ShortlistEntry.career_id.in_(career_ids)):
        entry.history = [{**h, "club_id": h["club_id"] + shift if h.get("club_id") else None} for h in entry.history or []]
        entry.honours = [key(k) for k in entry.honours or []]
    db.flush()
