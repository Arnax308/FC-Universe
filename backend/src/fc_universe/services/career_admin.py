"""Keeping the list of careers in step with the EA save folder.

A career lives as long as its save does. When the save disappears (deleted in game, or replaced
by a newer save of the same career, which is matched by identity), the career is removed unless
the user chose to keep it forever. Careers imported before that choice existed
(``is_preserved`` NULL) are only removed when they are an older copy of a live career.
"""

import logging
from datetime import datetime
from pathlib import Path

from sqlalchemy import or_
from sqlalchemy.orm import Session

from fc_universe.config import settings
from fc_universe.models import (
    Award, Career, Club, ClubSeasonStats, Competition, CompetitionChampion, CompetitionFixture, CompetitionSeason,
    CompetitionTableRow, Manager,
    ManagerSeasonHistory, Player, PlayerMove, PlayerCompetitionStats, PlayerRating, PlayerSeasonStats, Record, Season, ShortlistEntry, TimelineEvent,
    Transfer,
)

logger = logging.getLogger(__name__)


def is_career_save(path: Path) -> bool:
    """Manager careers are CmMgrC<time>, and in FC 27 also CmMgrL<time>."""
    return path.is_file() and path.name[:6] in ("CmMgrC", "CmMgrL") and not path.suffix


def save_files(save_dirs: list[Path] | None = None) -> list[Path]:
    """Manager career saves of every supported game, oldest first."""
    files = [f for d in (save_dirs or settings.save_directories) if d.exists()
             for f in d.glob("CmMgr*") if is_career_save(f)]
    return sorted(files, key=lambda p: p.stat().st_mtime)


def live_identities(files: list[Path]) -> dict[str, Path]:
    """save_identifier -> newest file holding that career."""
    from fc_universe.parser.fbchunks import FbChunksParser

    parser, out = FbChunksParser(), {}
    for f in files:
        try:
            out[parser.read_header(f).save_identifier] = f  # files are oldest first
        except Exception:
            logger.warning(f"Could not read header of {f.name}")
    return out


def save_exists(career: Career, identities: dict[str, Path] | None = None) -> bool:
    if identities is not None and career.save_identifier in identities:
        return True
    return bool(career.save_file_path) and Path(career.save_file_path).is_file()


def delete_career(db: Session, career: Career) -> None:
    """Remove a career and everything in its universe."""
    cid = career.id
    season_ids = [s for (s,) in db.query(Season.id).filter(Season.career_id == cid)]
    player_ids = db.query(Player.id).filter(Player.career_id == cid)
    club_ids = db.query(Club.id).filter(Club.career_id == cid)
    comp_ids = db.query(Competition.id).filter(Competition.career_id == cid)
    db.query(PlayerSeasonStats).filter(or_(
        PlayerSeasonStats.season_id.in_(season_ids), PlayerSeasonStats.player_id.in_(player_ids),
    )).delete(synchronize_session=False)
    db.query(PlayerRating).filter(PlayerRating.player_id.in_(player_ids)).delete(synchronize_session=False)
    db.query(ClubSeasonStats).filter(or_(
        ClubSeasonStats.season_id.in_(season_ids), ClubSeasonStats.club_id.in_(club_ids),
    )).delete(synchronize_session=False)
    db.query(CompetitionSeason).filter(CompetitionSeason.competition_id.in_(comp_ids)).delete(
        synchronize_session=False)
    for model in (PlayerCompetitionStats, CompetitionChampion, CompetitionFixture, CompetitionTableRow, ManagerSeasonHistory, TimelineEvent, PlayerMove,
                  Transfer, Award, Record, Manager, ShortlistEntry):
        db.query(model).filter(model.career_id == cid).delete(synchronize_session=False)
    for model in (Player, Club, Competition, Season):
        db.query(model).filter(model.career_id == cid).delete(synchronize_session=False)
    db.query(Career).filter(Career.id == cid).delete(synchronize_session=False)


def prune_missing(db: Session, identities: dict[str, Path], folders: set[Path]) -> list[str]:
    """Delete careers whose save is gone, unless kept forever. Returns removed career names.

    ``folders`` are the save folders that hold at least one career. A career whose own folder
    isn't among them is left alone, so uninstalling one game or a missing drive never wipes
    that game's history.
    """
    if not folders:
        return []
    careers = db.query(Career).all()
    live = {
        c.id: (c.game_version, (c.name or "").lower(), (c.manager_name or "").lower())
        for c in careers if save_exists(c, identities)
    }
    removed = []
    for career in careers:
        # Untracked careers were promised their history: only the user removes them
        if career.is_preserved or career.is_tracked is False or career.id in live:
            continue
        if not career.save_file_path or Path(career.save_file_path).parent not in folders:
            continue
        if career.is_preserved is None:
            # Imported before "keep forever" existed: only drop it when it is an older copy of a
            # career that is still live; otherwise the user decides.
            key = (career.game_version, (career.name or "").lower(), (career.manager_name or "").lower())
            if key not in live.values():
                continue
        logger.info(f"Save for career {career.id} ('{career.name}') is gone; removing it")
        removed.append(career.name)
        delete_career(db, career)
    if removed:
        db.commit()
    return removed


def sync_save_folder(db_factory) -> dict:
    """Import every save that is new or changed since its last import, then prune careers whose
    save no longer exists. Imports are idempotent, so this is always safe to run."""
    from fc_universe.parser.fbchunks import FbChunksParser, apply_team_offset_overrides
    from fc_universe.services.import_service import IMPORT_VERSION, ImportService

    files = save_files()
    identities = live_identities(files)
    apply_team_offset_overrides(settings.team_id_offset)
    parser = FbChunksParser()
    synced, failed = [], []
    for save_id, save_file in identities.items():  # oldest first: newest career ends up on top
        db = db_factory()
        try:
            career = db.query(Career).filter(Career.save_identifier == save_id).first()
            modified = datetime.utcfromtimestamp(save_file.stat().st_mtime)
            if career and career.is_tracked is False:
                if career.save_file_path != str(save_file):  # follow the save without reading it
                    db.query(Career).filter(Career.id == career.id).update(
                        {"save_file_path": str(save_file), "updated_at": career.updated_at})
                    db.commit()
                continue
            if (career and career.updated_at and career.updated_at >= modified
                    and (career.import_version or 0) >= IMPORT_VERSION):
                if career.save_file_path != str(save_file):
                    career.save_file_path = str(save_file)
                    db.commit()
                continue
            logger.info(f"Syncing save {save_file.name}...")
            career = ImportService(db).import_save(parser.parse(save_file))
            synced.append(career.name)
        except Exception:
            logger.exception(f"Import of {save_file.name} failed")
            failed.append(save_file.name)
        finally:
            db.close()

    db = db_factory()
    try:
        removed = prune_missing(db, identities, folders=set() if failed else {f.parent for f in files})
    finally:
        db.close()
    return {"synced": synced, "failed": failed, "removed": removed}
