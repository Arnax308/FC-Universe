"""Backup API routes: save every career to one file, and bring careers back from it."""

import shutil
import tempfile
from datetime import date
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool

from fc_universe.database import get_db
from fc_universe.services.backup import NotABackup, careers_in, restore_careers, unpack_backup, write_backup

router = APIRouter(tags=["backup"])

# The backup being looked at, between choosing the file and choosing careers. Gone when the app closes.
_opened = tempfile.TemporaryDirectory(prefix="fc-universe-", ignore_cleanup_errors=True)


@router.get("/backup")
def download_backup(db: Session = Depends(get_db)):
    """Every career with its whole history, as one file."""
    folder = Path(tempfile.mkdtemp(prefix="fc-universe-backup-"))
    try:
        packed = write_backup(db.get_bind(), folder)
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return FileResponse(packed, media_type="application/octet-stream",
                        filename=f"FC Universe {date.today().isoformat()}.fcuniverse",
                        background=BackgroundTask(shutil.rmtree, folder, ignore_errors=True))


@router.post("/backup/open")
async def open_backup(request: Request, db: Session = Depends(get_db)):
    """Read a backup sent as the request's body and list its careers. Changes nothing yet."""
    # Browsers don't let other websites send this type without asking first
    if request.headers.get("content-type") != "application/octet-stream":
        raise HTTPException(status_code=415, detail="Send the backup file itself")
    folder = Path(tempfile.mkdtemp(dir=_opened.name))
    with open(folder / "upload", "wb") as f:
        async for chunk in request.stream():
            f.write(chunk)
    try:
        made = await run_in_threadpool(unpack_backup, folder / "upload", folder / "universe.db")
        careers = await run_in_threadpool(careers_in, folder / "universe.db", db)
    except NotABackup as e:
        shutil.rmtree(folder, ignore_errors=True)
        raise HTTPException(status_code=400, detail=str(e))
    (folder / "upload").unlink()
    for other in Path(_opened.name).iterdir():  # one at a time is enough
        if other != folder:
            shutil.rmtree(other, ignore_errors=True)
    return {"token": folder.name, "created_at": made, "careers": careers}


class Restore(BaseModel):
    token: str
    careers: list[int]


@router.post("/backup/restore")
def restore(body: Restore, db: Session = Depends(get_db)):
    """Bring the chosen careers back from the opened backup, replacing the ones already here."""
    folder = next((f for f in Path(_opened.name).iterdir() if f.name == body.token), None)
    if not folder:
        raise HTTPException(status_code=410, detail="The app was restarted since. Choose the backup file again.")
    known = {c["id"] for c in careers_in(folder / "universe.db", db)}
    if not body.careers or not known.issuperset(body.careers):
        raise HTTPException(status_code=400, detail="Choose at least one career from the backup")
    engine = db.get_bind()
    db.close()
    return {"restored": restore_careers(engine, folder / "universe.db", body.careers)}
