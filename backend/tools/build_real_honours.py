"""Build data/real_honours.json.gz: what real players won, and where they played, in real life.

Career saves know nothing from before the career began, so the app ships this list. It comes from
English Wikipedia (honours and club careers, CC BY-SA 4.0). Rebuild it for a new game with a list
of its players:

    python tools/build_real_honours.py WORKDIR

WORKDIR holds ``players.json``, {EA player id: [name, birth date, overall, ...]}. What was read is
cached there, so a run can be stopped and started again.
"""

import base64
import gzip
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

from wiki_honours import birth_date, career_text, club_career, fold, honours

OUT = Path(__file__).parents[1] / "src" / "fc_universe" / "data" / "real_honours.json.gz"
API = "https://en.wikipedia.org/w/api.php"
AGENT = {"User-Agent": "football-honours-dataset/1.0 (offline hobby stats app)", "Accept-Encoding": "gzip"}


def same_person(name: str, title: str) -> float:
    """0-1: how well a game name fits a Wikipedia title, given the birth dates already match."""
    a = fold(name).replace(".", " ").replace("-", " ").split()
    b = fold(title.split(" (")[0]).replace(".", " ").replace("-", " ").split()
    if not a or not b:
        return 0
    if a == b:
        return 1
    shared = set(a) & set(b)
    if any(len(w) > 2 for w in shared):
        return 0.7 + 0.2 * len(shared) / max(len(a), len(b))
    if len(a[0]) > 2 and (b[0].startswith(a[0]) or a[0].startswith(b[0])):  # Vini Jr. / Vinícius Júnior
        return 0.6
    close = max(SequenceMatcher(None, x, y).ratio() for x in a for y in b if len(x) > 3 or len(y) > 3) \
        if any(len(w) > 3 for w in a + b) else 0
    return 0.55 if close >= 0.8 else 0


def same_birthday(asked: str, page: dict, dob: str) -> bool:
    """The game's dates have slips: under the very same name, one wrong part (or day and month
    swapped) is still the same person."""
    born = page["born"]
    if born == dob or not born:
        return born == dob
    (y, m, d), theirs = dob.split("-"), born.split("-")
    slip = theirs == [y, d, m] or sum(a == b for a, b in zip((y, m, d), theirs)) == 2
    return slip and abs(int(theirs[0]) - int(y)) <= 1 and same_person(asked.split(" (")[0], page["title"]) == 1


class Wikipedia:
    """One request after the other, waiting as long as the server asks. Pages are reduced to what
    is needed and cached in the work folder."""

    def __init__(self, work: Path):
        self.cache = work / "pages.jsonl"
        self.pages = {}
        if self.cache.exists():
            with self.cache.open(encoding="utf-8") as f:
                self.pages = {row["asked"]: row for row in map(json.loads, f)}
            for row in self.pages.values():  # read again: the reader may have learned a new way to write dates
                row["born"] = row["born"] or birth_date(zlib.decompress(base64.b85decode(row["text"])).decode())

    def ask(self, **query) -> dict:
        query |= {"action": "query", "format": "json", "formatversion": 2, "maxlag": 5}
        while True:
            try:
                request = urllib.request.Request(API, urllib.parse.urlencode(query).encode(), AGENT)
                with urllib.request.urlopen(request, timeout=60) as r:
                    raw = r.read()
                    body = json.loads(gzip.decompress(raw) if r.headers.get("Content-Encoding") == "gzip" else raw)
                if "error" not in body:
                    time.sleep(0.3)
                    return body.get("query", {})
                wait, why = 10, body["error"].get("code")
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                headers = getattr(e, "headers", None)
                wait, why = int(headers and headers.get("Retry-After") or 30), e
            print("waiting", wait, why, flush=True)
            time.sleep(wait)

    def read(self, titles) -> None:
        todo = [t for t in dict.fromkeys(titles) if t not in self.pages]
        print(len(todo), "pages to read", flush=True)
        while todo:
            batch, todo = todo[:50], todo[50:]
            body = self.ask(prop="revisions", rvprop="content", rvslots="main", redirects=1, titles="|".join(batch))
            names = {n["from"]: n["to"] for k in ("normalized", "redirects") for n in body.get(k, [])}
            pages = {p["title"]: p for p in body.get("pages", [])}
            with self.cache.open("a", encoding="utf-8") as f:
                for asked in batch:
                    title = asked
                    for _ in range(3):
                        title = names.get(title, title)
                    page = pages.get(title, {})
                    if page and "revisions" not in page and not page.get("missing") and not page.get("invalid"):
                        todo.append(asked)  # the reply was too big to hold all fifty
                        continue
                    text = page["revisions"][0]["slots"]["main"]["content"] if "revisions" in page else ""
                    # The text itself is kept, so a better reader never has to download it again
                    row = {"asked": asked, "title": title, "born": birth_date(text),
                           "text": base64.b85encode(zlib.compress(career_text(text).encode(), 9)).decode()}
                    self.pages[asked] = row
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")

    def born_on(self, dob: str) -> list[str]:
        """Footballers whose infobox carries this birth date."""
        y, m, d = (int(x) for x in dob.split("-"))
        found = self.ask(list="search", srlimit=50, srprop="", srnamespace=0,
                         srsearch=f'insource:"{y}|{m}|{d}" insource:"infobox football biography"')
        return [p["title"] for p in found.get("search", [])]


def match(work: Path, wiki: Wikipedia, guess_from: int = 70, search_from: int = 78) -> dict[str, str]:
    """{EA player id: Wikipedia title}. A page only counts when its birth date is the player's.
    Namesakes are only looked into for the better players (by overall rating)."""
    players = json.loads((work / "players.json").read_text(encoding="utf-8"))
    found = {}
    for pattern, least in (("{0}", 0), ("{0} (footballer)", guess_from), ("{0} (footballer, born {1})", guess_from)):
        guesses = {pid: pattern.format(p[0].replace("|", ""), p[1][:4]) for pid, p in players.items()
                   if pid not in found and (p[2] or 0) >= least}
        wiki.read(guesses.values())
        found |= {pid: t for pid, t in guesses.items() if same_birthday(t, wiki.pages[t], players[pid][1])}
        print(pattern, len(found), "players found", flush=True)

    # The game shortens many names ("Vini Jr."): one search per birth date for the best players
    seen_file = work / "born_on.json"
    seen = json.loads(seen_file.read_text(encoding="utf-8")) if seen_file.exists() else {}
    dates = defaultdict(list)
    for pid, p in players.items():
        if pid not in found and (p[2] or 0) >= search_from:
            dates[p[1]].append(pid)
    print(len(dates), "birth dates to look up", flush=True)
    for n, dob in enumerate(dates):
        if dob not in seen:
            seen[dob] = wiki.born_on(dob)
        if n % 25 == 24 or n == len(dates) - 1:
            seen_file.write_text(json.dumps(seen, ensure_ascii=False), encoding="utf-8")
    maybe = {pid: sorted(((same_person(players[pid][0], t), t) for t in seen[dob]), reverse=True)
             for dob, pids in dates.items() for pid in pids}
    maybe = {pid: [(score, t) for score, t in ranked if score >= 0.55] for pid, ranked in maybe.items()}
    wiki.read(t for ranked in maybe.values() for _, t in ranked)
    for pid, ranked in maybe.items():
        ranked = [(score, t) for score, t in ranked if wiki.pages[t]["born"] == players[pid][1]]
        if ranked and (len(ranked) == 1 or ranked[0][0] > ranked[1][0]):
            found[pid] = ranked[0][1]
    print(len(found), "players found in all", flush=True)
    return found


def spelling(name: str) -> str:
    """The same for "Torneio Rio-São Paulo" and "Torneio Rio - Sao Paulo"."""
    return re.sub(r"[\W_]", "", fold(name))


def build(work: Path, titles: dict[str, str], pages: dict[str, dict]) -> None:
    players = json.loads((work / "players.json").read_text(encoding="utf-8"))
    strings, index, out = [], {}, {}

    def ref(text: str) -> int:
        if text not in index:
            index[text] = len(strings)
            strings.append(text)
        return index[text]

    read, spelt = {}, defaultdict(Counter)
    for pid, title in sorted(titles.items(), key=lambda kv: int(kv[0])):
        page = pages.get(title)
        text = zlib.decompress(base64.b85decode(page["text"])).decode() if page else ""
        read[pid] = honours(text), club_career(text)
        for _, name, _ in read[pid][0]:
            spelt[spelling(name)][name] += 1
    usual = {key: names.most_common(1)[0][0] for key, names in spelt.items()}

    for pid, (titles_won, clubs) in read.items():
        if not titles_won and not clubs:
            continue
        # A split season is stored as its negative start year: -2015 is 2015/16, 2015 is 2015
        won = [[ref(team), ref(usual[spelling(name)]), [-y if split else y for y, split in seasons]]
               for team, name, seasons in titles_won]
        clubs = [[start, end, ref(club), int(loan)] for start, end, club, loan in clubs]
        out[pid] = [int(players[pid][1][:4]), won, clubs]
    data = {"source": "English Wikipedia, December 2026 (CC BY-SA 4.0)", "strings": strings, "players": out}
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
    OUT.write_bytes(gzip.compress(raw, 9, mtime=0))
    print(len(out), "players,", sum(bool(v[1]) for v in out.values()), "with honours,", OUT.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    wikipedia = Wikipedia(folder)
    build(folder, match(folder, wikipedia), wikipedia.pages)
