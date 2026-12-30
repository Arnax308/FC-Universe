"""What differs between the EA FC games whose saves FC Universe reads.

EA keeps the same obfuscated table and field codes from year to year, but moves the "range low"
offsets that turn stored integers into real ids. FC 27's were measured by matching the same
clubs (507), leagues and players (16,782, by birth date) between an FC 26 and an FC 27 save.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Edition:
    key: str                 # "fc26"
    label: str               # "FC 26", stored as Career.game_version
    folder: str              # name of the game's folder in %LOCALAPPDATA%
    base_year: int           # season 1 is base_year/base_year+1
    id_prefix: str           # prefix of Career.save_identifier
    full_stats: bool         # stats for every player, not just the top 20 per competition
    # {table: {field: amount added to FC 26's range low}}
    range_low_shift: dict[str, dict[str, int]] = field(default_factory=dict)


FC26 = Edition("fc26", "FC 26", "EA SPORTS FC 26", 2025, "cm", False)
FC27 = Edition(
    "fc27", "FC 27", "EA SPORTS FC 27", 2026, "fc27", True,
    {
        "lyxL": {"mCXg": -2},                               # teams.teamid
        "onMQ": {"aQrQ": -2},                               # leagues.leagueid
        "qdZF": {"mCXg": -2, "aQrQ": -2, "PSlV": -2},       # leagueteamlinks
        "RrqT": {"mCXg": -2, "ykFq": -1},                   # teamplayerlinks
        "CxJp": {"mCXg": -2, "aQrQ": -2},                   # teamnationlinks
        "CZUM": {"ykFq": -1, "qvmK": 2000},                 # players.playerid, contractvaliduntil
        "Knen": {"mCXg": -1},                               # manager.teamid
        "rIsB": {"wDHM": -2, "ykFq": -1},                   # previousteam.previousteamid, playerid
    },
)

EDITIONS = (FC26, FC27)
BY_LABEL = {e.label: e for e in EDITIONS}


def edition_for(label: str | None) -> Edition:
    return BY_LABEL.get(label or "", FC26)
