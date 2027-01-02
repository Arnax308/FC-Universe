"""Search as you type over a whole career: no accents needed, any word order, small typos forgiven."""

import difflib

from sqlalchemy.orm import Session

from fc_universe.models import Career, Club, Player
from fc_universe.services.kept import Kept
from fc_universe.services.trophies import fold


# What people type for things the game calls something else
NICKNAMES = {
    "UEFA Champions League": "ucl", "UEFA Europa League": "uel", "UEFA Conference League": "uecl conference",
    "Ballon d'Or": "balon dor|ballon d or", "FIFA World Cup": "wc", "UEFA European Championship": "euro|euros",
    "Africa Cup of Nations": "afcon", "European Golden Shoe": "golden boot", "Premier League": "epl|prem",
    "United States": "usa|america", "Netherlands": "holland", "Ivory Coast": "cote divoire", "Turkey": "turkiye",
    "South Korea": "korea republic", "UAE": "united arab emirates", "China PR": "china",
}
CLUB_NICKNAMES = {  # by teamid; some clubs are unlicensed and carry made-up names
    1: "gunners", 5: "cfc", 9: "lfc", 10: "man city|mcfc", 11: "man utd|man united|mufc", 18: "spurs",
    21: "bayern munich", 22: "bvb", 39: "atalanta", 115845: "atalanta", 44: "inter milan|internazionale", 131682: "inter milan|internazionale",
    46: "lazio", 47: "ac milan", 131681: "ac milan",
    52: "as roma", 73: "psg|paris sg|paris saint germain", 240: "atletico madrid", 241: "barca|fcb", 243: "rma",
    449: "real betis",
}


def match_score(words: list[str], text: str) -> int | None:
    """How well folded ``text`` answers the typed words: 0 is best, None is no match."""
    typed = " ".join(words)
    if text == typed:
        return 0
    parts = text.split()
    if len(typed) > 1 and all(w in parts for w in words):
        return 1
    if text.startswith(typed) or all(any(p.startswith(w) for p in parts) for w in words):
        return 2
    return 4 if len(typed) >= 4 and typed in text else None


class PlayerNames:
    """Every active player's folded name, best players first."""

    def __init__(self, db: Session, career_id: int):
        rows = db.query(Player.id, Player.known_name, Player.first_name, Player.last_name, Player.overall).filter(
            Player.career_id == career_id, Player.is_retired.isnot(True)).order_by(Player.overall.desc(), Player.id)
        self.names = [(pid, fold(known or f"{first or ''} {last or ''}")) for pid, known, first, last, _ in rows]
        self.words = None

    def find(self, query: str) -> list[int]:
        """Matching player ids, best match first and then best player first."""
        words = fold(query).split()
        if not words:
            return []
        hits = []
        for rank, (pid, name) in enumerate(self.names):
            if words[0] not in name:  # most names, and quicker to see
                continue
            score = match_score(words, name)
            if score is not None:
                hits.append((score, rank, pid))
        return [pid for _, _, pid in sorted(hits)]

    def correct(self, query: str) -> str | None:
        """The query with misspelt words replaced by the closest name in this career."""
        if self.words is None:
            self.words = {}
            for _, name in self.names:
                for w in name.split():
                    if len(w) > 3:
                        self.words.setdefault(w[0], {})[w] = None
        fixed = []
        for w in fold(query).split():
            known = self.words.get(w[0], {})
            if len(w) < 4 or w in known:
                fixed.append(w)
                continue
            close = difflib.get_close_matches(w, known, 1, 0.78)
            if not close:
                return None
            fixed.append(close[0])
        return " ".join(fixed)


_names = Kept()


def player_names(db: Session, career: Career) -> PlayerNames:
    """Kept until the career is synced again."""
    return _names.get(career.id, (career.updated_at, career.import_version), lambda: PlayerNames(db, career.id))


def best(query: str, options, text, limit: int) -> list:
    """The options that answer the query, best match first; ``text(option)`` may give several
    names split by "|". The order of the options settles ties."""
    words = fold(query).split()
    if not words:
        return []
    scored = []
    for i, option in enumerate(options):
        scores = [match_score(words, fold(name)) for name in text(option).split("|")]
        scores = [s for s in scores if s is not None]
        if scores:
            scored.append((min(scores), i, option))
    return [(score, option) for score, _, option in sorted(scored, key=lambda s: s[:2])[:limit]]


def club_rows(db: Session, career_id: int) -> list[Club]:
    return db.query(Club).filter(Club.career_id == career_id).order_by(Club.overall_rating.desc(), Club.id).all()
