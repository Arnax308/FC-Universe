"""Helpers shared by the API routers."""

from functools import lru_cache
from pathlib import Path

from sqlalchemy.orm import Session

from fc_universe.models import Career, Club, Competition, Season, TimelineEvent

BASE_SEASON_YEAR = 2025
TROPHY_PICTURES = Path(__file__).parent.parent / "data" / "image_cache" / "trophies"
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


@lru_cache
def trophy_picture(icon: str) -> str:
    """Address of a trophy's picture. Browsers keep these for days, so it changes when the file does."""
    path = TROPHY_PICTURES / f"{icon}.png"
    return f"/api/images/trophy/{icon}" + (f"?v={int(path.stat().st_mtime)}" if path.exists() else "")


def resolve_trophy_icon(name: str) -> str | None:
    """The trophy's PNG (served from data/image_cache/trophies), or None for the plain cup icon."""
    from fc_universe.services.trophies import GAME_LEAGUES, fold, trophy_title

    title = GAME_LEAGUES.get(fold(name)) or trophy_title(name or "")
    icon = TROPHY_ICONS.get(title)
    if not icon and any(k in title.lower() for k in (
            "ballon", "player of the year", "best player", "player of the season", "golden boot", "golden glove",
            "golden ball", "golden boy", "playmaker", "footballer of the year", "fifa men", "fifa women's player")):
        icon = "balondor"
    return trophy_picture(icon) if icon else None


TROPHY_ICONS = {  # title -> data/image_cache/trophies/<name>.png
    "UEFA Champions League": "ucl", "UEFA Women's Champions League": "ucl", "UEFA Europa League": "uel",
    "UEFA Conference League": "uecl", "UEFA Super Cup": "uefa_super_cup", "FIFA Club World Cup": "club_world_cup",
    "FIFA World Cup": "world_cup", "UEFA European Championship": "euro",
    "Copa Libertadores": "libertadores", "CONMEBOL Libertadores": "libertadores", "Libertadores": "libertadores",
    "Copa Sudamericana": "sudamericana", "CONMEBOL Sudamericana": "sudamericana", "Sudamericana": "sudamericana",
    "Premier League": "pl", "EFL Championship": "championship", "EFL League One": "league_one",
    "EFL League Two": "league_two", "FA Cup": "fa", "EFL Cup": "carabao", "EFL Trophy": "efl_trophy",
    "FA Community Shield": "community_shield", "Women's Super League": "wsl",
    "La Liga": "la_liga", "Segunda División": "segunda", "Copa del Rey": "copa_del_rey",
    "Supercopa de España": "supercopa", "Liga F": "liga_f",
    "Bundesliga": "bundesliga", "2. Bundesliga": "bundesliga_2", "DFB-Pokal": "dfb_pokal", "DFL-Supercup": "dfl_supercup",
    "Frauen-Bundesliga": "frauen_bundesliga",
    "Serie A": "seria_a", "Serie B": "serie_b", "Coppa Italia": "coppa_italia", "Supercoppa Italiana": "supercoppa_italiana",
    "Ligue 1": "ligue_1", "Ligue 2": "ligue_2", "Coupe de France": "coupe_de_france",
    "Trophée des Champions": "trophee_des_champions",
    "Eredivisie": "eredivisie", "KNVB Beker": "knvb_beker", "Primeira Liga": "primeira_liga",
    "Taça de Portugal": "taca_de_portugal", "Belgian Pro League": "belgian_pro_league", "Belgian Cup": "belgian_cup",
    "Scottish Premiership": "scottish_premiership", "Scottish Cup": "scottish_cup",
    "Austrian Bundesliga": "austrian_bundesliga", "Austrian Cup": "austrian_cup",
    "Swiss Super League": "swiss_super_league", "Swiss Cup": "swiss_cup", "Süper Lig": "super_lig",
    "Danish Superliga": "danish_superliga", "Allsvenskan": "allsvenskan", "Svenska Cupen": "svenska_cupen",
    "Eliteserien": "eliteserien", "Ekstraklasa": "ekstraklasa", "Romanian Liga I": "romania",
    "League of Ireland Premier Division": "league_of_ireland",
    "Major League Soccer": "mls", "U.S. Open Cup": "us_open_cup", "National Women's Soccer League": "nwsl",
    "Liga MX Apertura": "liga_mx", "Liga MX Clausura": "liga_mx", "Mexico Liga MX": "liga_mx",
    "Argentine Primera División": "argentina", "Saudi Pro League": "saudi", "K League 1": "k_league",
    "Chinese Super League": "chinese_super_league", "A-League Men": "a_league",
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
