"""Helpers shared by the API routers."""

from sqlalchemy.orm import Session

from fc_universe.models import Career, Club, Competition, Season, TimelineEvent

BASE_SEASON_YEAR = 2025
# "honour" = a title outside the headline competitions: shown in trophy cabinets, not the timeline
TROPHY_EVENT_TYPES = ("trophy", "honour")


def current_season_year(db: Session, career_id: int) -> int:
    season = db.query(Season).filter(Season.career_id == career_id, Season.is_current.is_(True)).first()
    return season.year if season else BASE_SEASON_YEAR


def season_label(year: int | None) -> str | None:
    return f"{year}/{(year + 1) % 100:02d}" if year else None


def club_brief(club: Club | None) -> dict | None:
    """The bits of a club every card in the UI needs (crest id + kit colours)."""
    if not club:
        return None
    return {
        "id": club.id,
        "game_id": club.game_id,
        "name": club.name,
        "league": club.league,
        "color_primary": club.color_primary,
        "color_secondary": club.color_secondary,
        "color_tertiary": club.color_tertiary,
    }


def user_club(db: Session, career: Career | None) -> Club | None:
    if not career or career.team_id is None:
        return None
    return db.query(Club).filter(Club.career_id == career.id, Club.game_id == career.team_id).first()


def resolve_trophy_icon(name: str) -> str | None:
    """The trophy's PNG (served from data/image_cache/trophies), or None for the plain cup icon."""
    from fc_universe.services.trophies import GAME_LEAGUES, fold, trophy_title

    title = GAME_LEAGUES.get(fold(name)) or trophy_title(name or "")
    icon = TROPHY_ICONS.get(title)
    if not icon and any(k in title.lower() for k in (
            "ballon", "player of the year", "best player", "player of the season", "golden boot", "golden glove",
            "golden ball", "golden boy", "playmaker", "footballer of the year", "fifa men", "fifa women's player")):
        icon = "balondor"
    return f"/api/images/trophy/{icon}" if icon else None


TROPHY_ICONS = {
    "UEFA Champions League": "ucl", "UEFA Women's Champions League": "ucl", "UEFA Europa League": "uel",
    "UEFA Conference League": "uecl", "Premier League": "pl", "Bundesliga": "bundesliga", "2. Bundesliga": "bundesliga",
    "Serie A": "seria_a", "La Liga": "la_liga", "Copa del Rey": "copa_del_rey", "Supercopa de España": "copa_del_rey",
    "Coppa Italia": "coppa_italia", "DFB-Pokal": "dfb_pokal", "EFL Cup": "carabao", "Ligue 1": "ligue_1",
    "Coupe de France": "coupe_de_france", "FA Cup": "fa", "FA Community Shield": "fa",
}


def classify_competition(comp: Competition | None) -> str:
    if not comp:
        return "other"
    name = comp.name.lower()
    if comp.type == "international":
        return "international"
    if "champions league" in name:
        return "champions_league"
    if "europa" in name or "conference" in name:
        return "europa_league"
    if comp.type == "league":
        return "league_title"
    if comp.type == "cup":
        return "domestic_cup"
    return "other"


def trophy_rows(db: Session, career_id: int, club_ids: list[int] | None = None):
    """Trophy events joined with season year, competition and club."""
    q = (
        db.query(TimelineEvent, Season.year, Competition, Club)
        .outerjoin(Season, Season.id == TimelineEvent.season_id)
        .outerjoin(Competition, Competition.id == TimelineEvent.related_competition_id)
        .outerjoin(Club, Club.id == TimelineEvent.related_club_id)
        .filter(TimelineEvent.career_id == career_id, TimelineEvent.event_type.in_(TROPHY_EVENT_TYPES))
    )
    if club_ids is not None:
        if not club_ids:
            return []
        q = q.filter(TimelineEvent.related_club_id.in_(club_ids))
    return q.order_by(Season.year.desc()).all()


def trophy_dict(event, year, comp, club) -> dict:
    name = comp.name if comp else event.description
    return {
        "name": name,
        "year": year,
        "season_label": season_label(year),
        "icon": resolve_trophy_icon(name),
        "category": classify_competition(comp),
        "club": club_brief(club),
        "description": event.description,
        "competition_id": comp.id if comp else None,
        "can_rename": can_rename(comp),
    }


def can_rename(comp: Competition | None) -> bool:
    """Competitions the save has no name for (small cups, mods) can be named by the user."""
    return bool(comp) and (bool(comp.is_renamed) or comp.name.startswith("Competition "))
