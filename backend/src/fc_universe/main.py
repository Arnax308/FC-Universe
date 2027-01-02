"""FastAPI application entry point."""

import mimetypes
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException

from fc_universe.config import settings
from fc_universe.database import SessionLocal, create_tables
from fc_universe.api import health, careers, players, clubs, images, timeline, career_profile, stats, fixtures, scouting, story, hall, backup
from fc_universe.logs import show_logs
from fc_universe.models import Career
from fc_universe.services.deals import career_deals
from fc_universe.services.search import player_names
from fc_universe.services.sync_process import sync_on_start


FRONTEND_DIST = Path(__file__).resolve().parents[3] / "frontend" / "dist"

show_logs()
mimetypes.add_type("text/javascript", ".js")  # some Windows programs register it as plain text


def prepare_pages() -> None:
    """Work out what the big pages (timeline, hall of fame, scouting) need for the career played
    last, so the first visit doesn't have to wait for it."""
    with SessionLocal() as db:
        career = db.query(Career).filter(Career.is_tracked.isnot(False)).order_by(Career.updated_at.desc()).first()
        if career:
            scouting.trophy_winners(db, career)  # needs the honours, and those the awards
            career_deals(db, career)
            player_names(db, career)


class Pages(StaticFiles):
    """The built frontend: its files, and its one page for every other address."""

    async def get_response(self, path, scope):
        try:
            response = await super().get_response(path, scope)
        except HTTPException as e:
            if e.status_code != 404 or scope["path"].startswith(("/api/", "/static/")):
                raise
            response = await super().get_response("index.html", scope)
        # Files in static/ are named after their contents; the rest is checked for changes each time
        named = scope["path"].startswith("/static/")
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable" if named else "no-cache"
        return response


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="API for FC Universe - EA Sports FC 26 and FC 27 Career Mode history tracking",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Initialize database
    create_tables()

    # Bring every career up to date with its save file
    sync_on_start(prepare_pages)

    # Include routers
    app.include_router(health.router, prefix=settings.api_prefix)
    app.include_router(careers.router, prefix=settings.api_prefix)
    app.include_router(players.router, prefix=settings.api_prefix)
    app.include_router(clubs.router, prefix=settings.api_prefix)
    app.include_router(images.router, prefix=settings.api_prefix)
    app.include_router(timeline.router, prefix=settings.api_prefix)
    app.include_router(career_profile.router, prefix=settings.api_prefix)
    app.include_router(stats.router, prefix=settings.api_prefix)
    app.include_router(fixtures.router, prefix=settings.api_prefix)
    app.include_router(scouting.router, prefix=settings.api_prefix)
    app.include_router(story.router, prefix=settings.api_prefix)
    app.include_router(hall.router, prefix=settings.api_prefix)
    app.include_router(backup.router, prefix=settings.api_prefix)

    if FRONTEND_DIST.exists():
        app.mount("/", Pages(directory=FRONTEND_DIST, html=True), name="pages")

    return app


app = create_app()
