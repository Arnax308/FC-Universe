"""What players have won: inside a career, and in real life before it began.

Career team titles count when the player was at the club on the day the title was decided, or in the
national squad that season. Real honours ship with the app in data/real_honours.json.gz (see tools/) and stop at the
career's first season.
"""

import gzip
import json
import re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

from sqlalchemy.orm import Session

from fc_universe.models import (
    Career, Club, Competition, CompetitionFixture, Player, PlayerMove, PlayerSeasonStats, Season, TimelineEvent,
)
from fc_universe.parser.editions import edition_for
from fc_universe.services.nations import NATIONS
from fc_universe.services.trophies import competition_title, fold, trophy_title, trophy_weight

DATA_FILE = Path(__file__).parents[1] / "data" / "real_honours.json.gz"
SEASON_OVER = 531  # club titles are settled by 31 May

NATION_NAMES = {fold(name) for name, _ in NATIONS.values()}
# Club words that differ between the games and Wikipedia
_FILLER = set("""fc cf afc sc ac ssc ssd rc cd ud sd ca cs sv as fk bk bb if sk sl us uc ss vfl vfb tsg fsv spvgg tsv bsc tsc
    ogc losc sco aj ea rcd krc kv kvc kaa rsc kaa rkc royal royale olympique stade balompie calcio de del la le club clube
    futebol women w wfc feminine femenino 1 04 05 07 09 29 63 96 98 99 1846 1893 1896 1899 1900 1904 1907 1909 1910 1913""".split())
_WORDS = {"utd": "united", "man": "manchester", "munchen": "munich", "sg": "saint germain", "mgladbach": "monchengladbach",
          "gladbach": "monchengladbach", "kobenhavn": "copenhagen", "st": "saint", "praha": "prague", "spurs": "tottenham",
          "koln": "cologne", "wien": "vienna", "beograd": "belgrade", "nottm": "nottingham", "albion": "", "hotspur": "",
          "hove": "", "wanderers": "", "city": "city"}
# Clubs whose name in the game no rule can match (unlicensed or shortened): Wikipedia name -> teamids
CLUB_IDS = {
    "Inter Milan": (44, 131682), "AC Milan": (47, 131681), "Lazio": (46, 115841), "Atalanta": (39, 115845),
    "Bayer Leverkusen": (32,), "Red Bull Salzburg": (191,), "PSV Eindhoven": (247,), "América": (1879,),
    "Rennes": (74,), "Lyon": (66,), "Olympique Lyonnais": (66,), "Marseille": (219,), "Braga": (1896,), "Brest": (378,),
    "Montpellier": (70,), "Troyes": (294,), "Dijon": (110569,), "Guingamp": (62,), "Nancy": (1823,), "Laval": (1814,),
    "Grenoble": (1805,), "Rodez": (111659,), "Dunkerque": (111276,), "Clermont": (1815,), "Betis": (449,),
    "Alavés": (463,), "Valladolid": (462,), "Sporting Gijón": (459,), "Oviedo": (110827,), "Celta": (450,),
    "Racing Santander": (456,), "Deportivo A Coruña": (242,), "Deportivo La Coruña": (242,), "Albacete": (1854,),
    "Mirandés": (110069,), "Athletic Bilbao": (448,), "Athletic Club": (448,), "Estoril": (10020,),
    "Eintracht Frankfurt": (1824,), "Borussia Mönchengladbach": (23,), "VfL Bochum": (160,), "Greuther Fürth": (165,),
    "Fortuna Düsseldorf": (110636,), "Eintracht Braunschweig": (110500,), "Alemannia Aachen": (1826,),
    "Waldhof Mannheim": (110532,), "Union SG": (2014,), "Union Saint-Gilloise": (2014,), "Sint-Truiden": (680,),
    "Charleroi": (670,), "Dender": (537,), "NEC": (1910,), "Volendam": (645,), "Rapid Wien": (254,), "Altach": (15009,),
    "OB": (272,), "Viborg": (1443,), "Tromsø": (418,), "Vålerenga": (920,), "HamKam": (1756,), "Aalesund": (1755,),
    "Legia Warsaw": (1871,), "AEK Athens": (278,), "Rapid București": (310,), "Dinamo București": (100757,),
    "Grasshoppers": (322,), "Grasshopper": (322,), "Alanyaspor": (113142,),
    "West Ham United": (19,), "Wolverhampton Wanderers": (110,), "West Bromwich Albion": (109,), "Norwich City": (1792,),
    "Preston North End": (1801,), "Ipswich Town": (94,), "Queens Park Rangers": (15,), "Huddersfield Town": (1939,),
    "Sheffield Wednesday": (1807,), "Charlton Athletic": (89,), "Milton Keynes Dons": (1798,), "Colchester United": (1935,),
    "Peterborough United": (1938,), "Shrewsbury Town": (127,), "Doncaster Rovers": (142,), "Northampton Town": (1930,),
    "Stockport County": (1931,), "Accrington Stanley": (110313,), "Heart of Midlothian": (80,),
    "St Patrick's Athletic": (423,), "New York Red Bulls": (689,), "New England Revolution": (691,), "Sporting Kansas City": (696,),
    "Seattle Sounders FC": (111144,), "Vancouver Whitecaps FC": (101112,), "San Jose Earthquakes": (111928,),
    "Philadelphia Union": (112134,), "Los Angeles FC": (112996,), "Red Bull Bragantino": (112472,),
    "Newell's Old Boys": (110396,), "Argentinos Juniors": (111019,), "Defensa y Justicia": (111710,),
    "Estudiantes": (101083,), "Talleres": (112670,), "Racing Club": (101085,), "San Lorenzo": (1013,),
    "Belgrano": (111022,), "Independiente Rivadavia": (111020,), "Independiente del Valle": (112908,),
    "Independiente Medellín": (101103,), "Santa Fe": (101104,), "Junior": (101101,), "Millonarios": (101105,),
    "Sønderjyske": (1447,), "Sandefjord": (1757,), "KFUM": (131491,), "Argeș Pitești": (100759,), "Virtus Entella": (113147,),
    "Querétaro": (110150,), "Ferencváros": (1874,), "HJK": (100325,), "Mjällby": (112072,), "Instituto": (110953,),
    "Central Córdoba SdE": (112965,), "Gimnasia LP": (101084,),
    "Universidad Católica": (110975,), "Melbourne Victory": (111397,), "Central Coast Mariners": (111396,),
    "Western Sydney Wanderers": (112427,), "Wellington Phoenix": (111766,), "Mohun Bagan": (113146,),
    "Lyon (W)": (116033,), "Olympique Lyonnais (W)": (116033,), "Eintracht Frankfurt (W)": (115997,),
    "West Ham United (W)": (116014,), "Bayer Leverkusen (W)": (115996,), "Fleury (W)": (116036,), "Dijon (W)": (116039,),
    "Marseille (W)": (132370,), "SGS Essen (W)": (116001,), "Levante (W)": (116333,), "Leicester City (W)": (116020,),
    "Athletic Club (W)": (116328,), "UD Tenerife (W)": (116332,), "UDG Tenerife (W)": (116332,),
    "London City Lionesses (W)": (132176,), "North Carolina Courage (W)": (116303,), "Kansas City Current (W)": (116309,),
    "Racing Louisville (W)": (116308,), "Chicago Red Stars (W)": (116305,), "OL Reign (W)": (116300,),
    "NJ/NY Gotham FC (W)": (116310,), "Sky Blue FC (W)": (116310,),
}


class Honour(NamedTuple):
    title: str
    season: str            # "2015/16" or "2015"
    order: float           # sorts by when it was won
    team: str | None       # as printed when the club isn't in this career
    club_id: int | None
    kind: str              # club, international, individual
    real: bool
    competition_id: int | None = None
    detail: str | None = None


@lru_cache(maxsize=1)
def real_data() -> dict:
    if not DATA_FILE.exists():
        return {"strings": [], "players": {}}
    return json.loads(gzip.decompress(DATA_FILE.read_bytes()))


def real_entry(player) -> list | None:
    """[birth year, honours, clubs] of a real player. Mods reuse ids, so the birth year must fit."""
    entry = real_data()["players"].get(str(player.game_id))
    return entry if entry and entry[0] == player.birth_year else None


def club_key(name: str) -> str:
    words = " ".join(_WORDS.get(w, w) for w in re.sub(r"[()/&]", " ", fold(name)).split()).split()
    return " ".join(w for w in words if w not in _FILLER) or fold(name)


class ClubFinder:
    """Finds a career's club for a name from real life."""

    def __init__(self, clubs: list[Club]):
        self.by_id = {c.id: c for c in clubs}
        self._game = {c.game_id: c for c in clubs}
        self._named = {}
        for c in sorted(clubs, key=lambda c: c.overall_rating or 0):  # the better club wins a clash
            self._named[(club_key(c.name), "(W)" in c.name)] = c

    def __call__(self, name: str, women: bool = False) -> Club | None:
        name = name + " (W)" if women else name
        for team_id in _CLUB_IDS.get((club_key(name), women), ()):
            if team_id in self._game:
                return self._game[team_id]
        return self._named.get((club_key(name), women))


_CLUB_IDS = {(club_key(name), "(W)" in name): ids for name, ids in CLUB_IDS.items()}


def is_national(team: str) -> bool:
    return fold(re.sub(r"\s+(U-?\d\d|Olympic|Youth|B)$", "", team)) in NATION_NAMES


def real_honours(player, base_year: int, clubs: ClubFinder) -> list[Honour]:
    entry = real_entry(player)
    if not entry:
        return []
    names, out = real_data()["strings"], []
    for team_ref, name_ref, years in entry[1]:
        team, title = names[team_ref], trophy_title(names[name_ref])
        if team == "International":  # a list under that heading: the player's country
            team = player.nationality or team
        kind = "individual" if team == "Individual" else "international" if is_national(team) else "club"
        club = None if kind == "individual" else clubs(team, player.gender == 1)
        for y in years:
            if not real_year_counts(y, base_year, team, title):
                continue
            season = f"{-y}/{(1 - y) % 100:02d}" if y < 0 else str(y)
            out.append(Honour(title, season, abs(y) + (0.5 if y < 0 else 0), None if kind == "individual" else team,
                              club.id if club else None, kind, True))
    return out


# Prizes named by one year that are decided before a career kicks off in July
_BY_JULY = re.compile(r"world cup|euro(?!pa)|championship|copa am|gold cup|nations league|finalissima|u-?\d\d|"
                      r"supercopa de esp|supercoppa ital")


def real_year_counts(year: int, base_year: int, team: str, title: str) -> bool:
    """Whether a real honour was won before the career. Negative years are split seasons
    (-2015 = 2015/16); in the summer the career starts, only what was over by July counts."""
    if year < 0:
        return -year < base_year
    return year < base_year or (year == base_year and bool(_BY_JULY.search(fold(title))))


# When a competition is decided if its final isn't on file: (name, years after the season's first, mmdd)
_DECIDED = [(re.compile(pattern), later, day) for pattern, later, day in (
    (r"supercopa de esp|supercoppa|trophee des champions", 1, 107),
    (r"super ?cup|supercopa|community shield", 0, 815),
    (r"apertura", 0, 1221),
    (r"^efl cup|carabao|league cup", 1, 321),
    (r"", 1, SEASON_OVER),
)]


def decided_on(name: str, year: int) -> int:
    """Usual day (yyyymmdd) a competition is won in the season that starts in ``year``."""
    later, day = next((later, day) for pattern, later, day in _DECIDED if pattern.search(fold(name)))
    return (year + later) * 10000 + day


def final_days(db: Session, career_id: int) -> dict[tuple[int, int], int]:
    """{(competition id, season id): day of the final} for the finals on file."""
    f = CompetitionFixture
    out = {}
    for comp, season, stage, date in db.query(f.competition_id, f.season_id, f.stage, f.date).filter(
            f.career_id == career_id, f.status.isnot(None), f.stage.ilike("%final%")):
        if re.search(r"(^|\s)finals?$", stage.lower()) and "semi" not in stage.lower() and "quarter" not in stage.lower():
            out[(comp, season)] = max(date, out.get((comp, season), 0))
    return out


def club_spells(player, moves: list[PlayerMove]) -> list[tuple[int, int, int]]:
    """[(club id, from date, until date)] the save vouches for."""
    out = [(m.to_club_id, m.joined_on or 0, m.left_on or 99999999) for m in moves if m.to_club_id]
    if player.joined_on and player.current_club_id:
        at = player.loan_from_id or player.current_club_id
        out.append((at, player.joined_on, 99999999))
        # When they joined the old club isn't known: take it they were there from the summer before
        if player.previous_club_id and player.previous_club_id not in {club for club, *_ in out}:
            out.append((player.previous_club_id, (player.joined_on // 10000 - 1) * 10000 + 701, player.joined_on - 1))
    return out


class CareerHonours:
    """Every title and award won inside one career, by player."""

    def __init__(self, db: Session, career: Career):
        self.base_year = edition_for(career.game_version).base_year
        seasons = {s.id: s for s in db.query(Season).filter(Season.career_id == career.id)}
        current = next((s.year for s in seasons.values() if s.is_current), self.base_year)
        self.players: dict[int, list[Honour]] = defaultdict(list)

        finals = final_days(db, career.id)
        won = defaultdict(list)  # club id -> [(season year, day decided, title, kind, competition id)]
        events = db.query(TimelineEvent, Competition).join(
            Competition, Competition.id == TimelineEvent.related_competition_id).filter(
            TimelineEvent.career_id == career.id, TimelineEvent.event_type.in_(("trophy", "honour")))
        for e, comp in events:
            if e.season_id in seasons and e.related_club_id:
                year = seasons[e.season_id].year
                day = finals.get((comp.id, e.season_id)) or decided_on(comp.name, year)
                kind = "international" if comp.type == "international" else "club"
                won[e.related_club_id].append((year, day, competition_title(comp), kind, comp.id))
        if not won:
            return

        spells = defaultdict(list)  # player id -> [(club id, from, until)], where the save has dates
        moves = defaultdict(list)
        for m in db.query(PlayerMove).filter(PlayerMove.career_id == career.id):
            moves[m.player_id].append(m)
        columns = (Player.id, Player.joined_on, Player.current_club_id, Player.previous_club_id, Player.loan_from_id)
        loans, left = {}, {}
        for p in db.query(*columns).filter(Player.career_id == career.id):
            spells[p.id] = club_spells(p, moves.get(p.id, []))
            if p.loan_from_id:
                loans[p.id] = (p.loan_from_id, p.current_club_id)
            if p.joined_on and p.previous_club_id:
                left[p.id] = (p.previous_club_id, p.joined_on)

        # Squads seen season by season speak for national teams, and for clubs without dates
        rows = db.query(PlayerSeasonStats.player_id, PlayerSeasonStats.season_id, PlayerSeasonStats.club_id,
                        PlayerSeasonStats.national_team_id).filter(PlayerSeasonStats.season_id.in_(seasons))
        rows = [(pid, seasons[sid].year, club, nation) for pid, sid, club, nation in rows]
        squad = {(pid, year): club for pid, year, club, _ in rows}
        credit = {(pid, club, title) for pid, known in spells.items() for club, start, end in known
                  for title in won.get(club, ()) if start <= title[1] <= end
                  and loans.get(pid) != (club, squad.get((pid, title[0])))}  # out on loan that season
        for pid, year, club, nation in rows:
            known = spells.get(pid, ())
            for cid in (club, nation):
                if cid not in won:
                    continue
                until = 99999999
                if cid == club and any(s[0] == cid for s in known):  # the dates decide
                    if left.get(pid, (None,))[0] != cid or any(m.to_club_id == cid for m in moves.get(pid, ())):
                        continue
                    until = left[pid][1]  # when they joined isn't known, but when they left is
                # Titles are often first seen in the next pre-season, before the season has a row of
                # its own: this season's squad then vouches for last season
                last_too = year == current and (pid, year - 1) not in squad and (cid == nation or not known)
                credit |= {(pid, cid, title) for title in won[cid]
                           if title[1] < until and (title[0] == year or (last_too and title[0] == year - 1))}
        for pid, club, (year, _, title, kind, comp_id) in sorted(credit):
            self.players[pid].append(Honour(title, f"{year}/{(year + 1) % 100:02d}", year + 0.5, None, club, kind, False,
                                            comp_id))

    def add_awards(self, seasons: list[dict]) -> None:
        for season in seasons:
            for a in season["awards"]:
                if a["player"]:
                    league = competition_title_from_name(a["competition"])
                    title = f"{league} {a['name']}" if league else a["name"]
                    club = a["club"]["id"] if a.get("club") else None
                    self.players[a["player"]["id"]].append(Honour(
                        title, season["season_label"], season["season_year"] + 0.5, None, club, "individual", False,
                        None, None))


def competition_title_from_name(name: str | None) -> str | None:
    """League titles for award names, which only carry the game's own league name."""
    if not name:
        return None
    from fc_universe.services.trophies import GAME_LEAGUES
    return GAME_LEAGUES.get(fold(name)) or trophy_title(name)


_cache: dict[int, tuple] = {}


def career_honours(db: Session, career: Career) -> CareerHonours:
    """Kept until the career is synced again."""
    from fc_universe.api.stats import _cached_awards
    stamp = (career.updated_at, career.import_version)
    hit = _cache.get(career.id)
    if not hit or hit[0] != stamp:
        index = CareerHonours(db, career)
        index.add_awards(_cached_awards(db, career.id))
        hit = (stamp, index)
        _cache[career.id] = hit
    return hit[1]


def forget(career_id: int) -> None:
    _cache.pop(career_id, None)


def tally(honours: list[Honour], limit: int | None = None) -> list[dict]:
    """[{title, count, real}], the most telling first."""
    count, kind, real = defaultdict(int), {}, defaultdict(lambda: True)
    for h in honours:
        count[h.title] += 1
        kind[h.title] = h.kind
        real[h.title] = real[h.title] and h.real
    order = sorted(count, key=lambda t: (-trophy_weight(t, kind[t]), -count[t], t))
    return [{"title": t, "count": count[t], "kind": kind[t], "real": real[t]} for t in order[:limit]]
