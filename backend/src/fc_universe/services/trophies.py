"""One name per trophy, whichever game or website it comes from.

EA renames leagues every year ("Spain Primera División", "LALIGA EA SPORTS") and Wikipedia has its
own names, so trophies are compared and shown under one title.
"""

import re
import unicodedata
from functools import lru_cache

LEAGUE_TITLES = {  # by leagueid
    1: "Danish Superliga", 4: "Belgian Pro League", 10: "Eredivisie", 13: "Premier League", 14: "EFL Championship",
    16: "Ligue 1", 17: "Ligue 2", 19: "Bundesliga", 20: "2. Bundesliga", 31: "Serie A", 32: "Serie B",
    39: "Major League Soccer", 41: "Eliteserien", 50: "Scottish Premiership", 53: "La Liga", 54: "Segunda División",
    56: "Allsvenskan", 60: "EFL League One", 61: "EFL League Two", 65: "League of Ireland Premier Division",
    66: "Ekstraklasa", 68: "Süper Lig", 80: "Austrian Bundesliga", 83: "K League 1", 189: "Swiss Super League",
    308: "Primeira Liga", 330: "Romanian Liga I", 350: "Saudi Pro League", 351: "A-League Men",
    353: "Argentine Primera División", 1003: "Copa Libertadores", 1014: "Copa Sudamericana",
    2012: "Chinese Super League", 2076: "3. Liga", 2149: "Indian Super League", 2215: "Frauen-Bundesliga",
    2216: "Women's Super League", 2218: "Première Ligue", 2221: "National Women's Soccer League", 2222: "Liga F",
}
_ALIASES = {
    "UEFA Champions League": ("European Cup",),
    "UEFA Europa League": ("UEFA Cup",),
    "UEFA Conference League": ("UEFA Europa Conference League",),
    "UEFA European Championship": ("UEFA EURO", "UEFA Euro", "European Championship"),
    "FIFA World Cup": ("World Cup",),
    "Copa América": ("South American Championship", "South American Championship (football)"),
    "EFL Cup": ("EFL Cup (Carabao)", "Football League Cup", "League Cup", "Carabao Cup"),
    "FA Community Shield": ("Community Shield", "FA Charity Shield", "Charity Shield"),
    "DFL-Supercup": ("DFL-Supercup", "Franz Beckenbauer Supercup", "DFL Supercup", "Franz Beckenbauer Super Cup"),
    "KNVB Beker": ("KNVB Cup",),
    "Austrian Cup": ("ÖFB-Cup", "ÖFB Cup"),
    "U.S. Open Cup": ("US Open Cup", "Lamar Hunt U.S. Open Cup"),
    "Austrian Bundesliga": ("Austrian Football Bundesliga",),
    "Belgian Pro League": ("Belgian First Division A", "Belgian Pro League A"),
    "Argentine Primera División": ("AFA Liga Profesional de Fútbol", "Argentine Primera División (football)",),
    "Süper Lig": ("Turkish Süper Lig",),
    "Liga F": ("Primera División (women)", "Primera División Femenina"),
    "Première Ligue": ("Division 1 Féminine", "Première Ligue (women)"),
    "Women's Super League": ("FA WSL", "FA Women's Super League", "Women's Super League (England)"),
    "Olympic gold medal": ("Football at the Summer Olympics", "Summer Olympics", "Olympic Games", "Olympics",
                           "Summer Olympic Games"),
    "FIFA Club World Cup": ("Club World Cup",),
    "CONCACAF Champions Cup": ("CONCACAF Champions League",),
    "Coupe de France Féminine": ("Coupe de France féminine",),
    "Romanian Liga I": ("Liga I",),
    "Danish Superliga": ("Superliga",),
    "Swiss Super League": ("Super League (Switzerland)",),
    "UEFA Men's Player of the Year": ("UEFA Men's Player of the Year Award", "UEFA Best Player in Europe Award"),
    "The Best FIFA Men's Player": ("FIFA The Best Men's Player", "The Best FIFA Men's Player of the Year"),
}


@lru_cache(maxsize=200_000)
def fold(text: str | None) -> str:
    """Lower case without accents: "Mbappé" and "mbappe" are the same search."""
    text = (text or "").translate(_LETTERS)
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)).lower()
    return " ".join(re.sub(r"[’'`.]", "", text).replace("-", " ").split())


_LETTERS = str.maketrans({"ø": "o", "Ø": "O", "ł": "l", "Ł": "L", "ß": "ss", "đ": "d", "Đ": "D", "ı": "i",
                          "æ": "ae", "Æ": "Ae", "ð": "d", "þ": "th", "œ": "oe"})
_TITLE_BY_FOLD = {fold(t): t for t in [*LEAGUE_TITLES.values(), *_ALIASES]}
_TITLE_BY_FOLD |= {fold(alias): title for title, aliases in _ALIASES.items() for alias in aliases}


@lru_cache(maxsize=50_000)
def trophy_title(name: str) -> str:
    """The one name a trophy goes by."""
    key = fold(name)
    if re.fullmatch(r"(fifa )?ballon dor( winner)?", key):
        return "Ballon d'Or"
    if "the best fifa mens player" in key:
        return "The Best FIFA Men's Player"
    return _TITLE_BY_FOLD.get(key, name)


def competition_title(comp) -> str:
    """Title of a career competition; a name the user gave it always wins."""
    if comp.is_renamed:
        return comp.name
    if comp.type == "league" and comp.game_id in LEAGUE_TITLES:
        return LEAGUE_TITLES[comp.game_id]
    return trophy_title(comp.name)


_WEIGHTS = {
    "Ballon d'Or": 100, "Ballon d'Or Féminin": 100, "FIFA World Cup": 95, "FIFA Women's World Cup": 95,
    "UEFA Champions League": 90, "UEFA Women's Champions League": 90, "UEFA European Championship": 80,
    "UEFA Women's Championship": 80, "Copa América": 78, "The Best FIFA Men's Player": 76, "Copa Libertadores": 70,
    "Africa Cup of Nations": 66, "UEFA Europa League": 60, "European Golden Shoe": 58, "Premier League": 56,
    "La Liga": 55, "Serie A": 54, "Bundesliga": 53, "Ligue 1": 50, "FIFA Club World Cup": 48,
    "UEFA Conference League": 46, "UEFA Nations League": 45, "Olympic gold medal": 44, "Golden Boy": 40, "Kopa Trophy": 40,
    "FA Cup": 38, "Copa del Rey": 37, "Liga F": 36, "Women's Super League": 36,
}


def trophy_weight(title: str, kind: str) -> int:
    """How much a trophy says about a player, for picking the few to show on a scouting card."""
    if title in _WEIGHTS:
        return _WEIGHTS[title]
    low = title.lower()
    if re.search(r"under-?\d\d|\bu-?\d\d|youth|development|reserve|division i |super ?cup|supercopa|supercoppa|shield|super cup", low):
        return 8
    if kind == "individual":
        return 34 if re.search(r"player of the (year|season)|footballer of the year|golden (boot|ball|glove)", low) else 18
    return 30 if title in LEAGUE_TITLES.values() else 20


# What each game calls its leagues, for places that only have the name
GAME_LEAGUES = {fold(name): LEAGUE_TITLES[league] for league, names in {
    1: ("Denmark Superliga", "3F Superliga"), 4: ("Belgium Pro League", "1A Pro League"),
    10: ("Holland Eredivisie",), 13: ("England Premier League",), 14: ("England Championship",),
    16: ("France Ligue 1", "Ligue 1 McDonald's"), 17: ("France Ligue 2", "Ligue 2 BKT"),
    19: ("Germany 1. Bundesliga",), 20: ("Germany 2. Bundesliga", "Bundesliga 2"),
    31: ("Italy Serie A", "Serie A Enilive"), 32: ("Italy Serie B", "Serie BKT"),
    39: ("USA Major League Soccer", "MLS"), 41: ("Norway Eliteserien",), 50: ("Scotland Premiership", "Scottish Prem"),
    53: ("Spain Primera División", "LALIGA EA SPORTS"), 54: ("Spain Segunda División", "LALIGA HYPERMOTION"),
    56: ("Sweden Allsvenskan",), 60: ("England League One",), 61: ("England League Two",),
    65: ("Rep. Ireland Premier Division", "SSE Airtricity PD"), 66: ("Poland Ekstraklasa", "PKO BP Ekstraklasa"),
    68: ("Turkey Süper Lig", "Trendyol Süper Lig"), 80: ("Austria Bundesliga", "Ö. Bundesliga"),
    83: ("Korea K League 1",), 189: ("Switzerland Super League", "Brack Super League"),
    308: ("Portugal Primeira Liga", "Liga Portugal"), 330: ("Romania Liga I",), 350: ("ROSHN Saudi League",),
    351: ("Australia A-League", "A-League"), 353: ("Argentina Primera División", "LPF"),
    2012: ("China Super League", "CSL"), 2076: ("Germany 3. Liga",), 2149: ("ISL",),
    2215: ("Germany Frauen-Bundesliga", "GPFBL"), 2216: ("England WSL", "Barclays WSL"),
    2218: ("France 1 Women's League", "Arkema PL"), 2221: ("USA NWSL", "NWSL"),
    2222: ("Spain Liga F Femenina", "Liga F Moeve"),
}.items() for name in names}
