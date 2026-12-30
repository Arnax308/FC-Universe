"""Turn a footballer's English Wikipedia page into honours and a club career.

Used by build_real_honours.py; nothing here runs inside the app. Wikipedia writes honours as a
club in bold followed by one bullet per competition, with the seasons won:

    '''Real Madrid'''
    * [[UEFA Champions League]]: [[2023-24 UEFA Champions League|2023-24]]; runner-up: 2024-25
"""

import html
import re
import unicodedata

DASH = re.compile(r"[‐-―−]")
NOT_WON = re.compile(
    r"runners?[ -]?up|second[ -]place|third[ -]place|2nd|3rd|fourth|bronze|silver|finalists?|nomin|shortlist|"
    r"promot|play-?offs?|podium|medal|participa|semi-?final|relegat", re.I)
SEASON = re.compile(r"(?<!\d)((?:18|19|20)\d\d)(?:\s*[-/]\s*((?:19|20)?\d\d))?(?!\d)")
PLACE = r"(\d+)(?:st|nd|rd|th)\b(?: place)?"
INDIVIDUAL = re.compile(r"individual|personal|awards?\b", re.I)
SKIP = re.compile(r"manager|coach|orders?\b|decoration|records?\b|media|ranking|selection|other|honorary|statistics", re.I)
# Awards a scout cares about; weekly and monthly prizes and "team of the ..." lists are noise
AWARD = re.compile(
    r"ballon d.?or(?! dream)|best fifa|fifa world player|player of the (?:year|season)|footballer of the year|"
    r"golden (?:boot|shoe|glove|ball|boy|girl|foot)|top (?:goal)?scorer|capocannoniere|pichichi|zamora|"
    r"kopa trophy|yashin trophy|gerd m.?ller|puskas|best player|mvp|most valuable|young player|"
    r"world cup .*(?:ball|boot|glove)|onze d.?or|goal of the (?:year|tournament)|playmaker", re.I)
AWARD_NOISE = re.compile(r"month|week|match|round|team of|squad of|xi\b|\b1?11\b|nominee|shortlist|dream team|academy|"
                         r"all-star|fans|supporters|\bclub player\b", re.I)


HONOURS = re.compile(r"^==\s*(?:Career )?(?:Honou?rs|Achievements|Titles)[^=\n]*==\s*$", re.M | re.I)
NEXT_HEADING = re.compile(r"^==[^=].*$", re.M)


def fold(text: str) -> str:
    """Lower case without accents, so "Mbappé" and "mbappe" compare equal."""
    text = (text or "").replace("ø", "o").replace("Ø", "O").replace("ł", "l").replace("Ł", "L").replace("ß", "ss")
    text = text.replace("đ", "d").replace("Đ", "D").replace("ı", "i").replace("æ", "ae").replace("Æ", "Ae")
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)).lower()


def plain(wikitext: str) -> str:
    """Wikitext -> plain text: links become their label, references and templates go."""
    s = re.sub(r"<!--.*?-->", "", wikitext, flags=re.S)
    s = re.sub(r"<ref[^>]*/\s*>", "", s)
    s = re.sub(r"<ref[^>]*>.*?</ref>", "", s, flags=re.S)
    s = re.sub(r"\{\{(?:nowrap|small|abbr|lang\|[a-z-]+|ill)\|([^{}|]*)[^{}]*\}\}", r"\1", s, flags=re.I)
    while True:
        cut = re.sub(r"\{\{[^{}]*\}\}", "", s)
        if cut == s:
            break
        s = cut
    s = re.sub(r"\[\[(?:File|Image):(?:[^\[\]]|\[\[[^\]]*\]\])*\]\]", "", s, flags=re.I)
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\[https?:\S+ ?([^\]]*)\]", r"\1", s)
    s = re.sub(r"<[^>]+>", "", s)
    return DASH.sub("-", html.unescape(s))


def won_years(text: str) -> list[tuple[int, bool]]:
    """Seasons won in what follows the competition's name: [(start year, is a split season)].
    Everything after a "runner-up:" belongs to the runner-up places."""
    # "26th (2021), 1st (2023)" and "2021 (26th)" list places: only a first place is a win
    text = re.sub(PLACE + r"\s*\(([^()]*)\)", lambda m: f"{m[2]} " if m[1] == "1" else "", text)
    text = re.sub(SEASON.pattern + r"\s*\(\s*" + PLACE + r"[^()]*\)", lambda m: m[0] if m[3] == "1" else "", text)
    out = []
    for part in re.split(r"[;(]", text):
        label, colon, rest = part.partition(":")
        if NOT_WON.search(label if colon else part):
            if colon:
                break  # "...; runner-up: 2015, 2016": the rest of the line lists those
            continue
        for m in SEASON.finditer(rest if colon else part):
            year, end = int(m[1]), m[2]
            split = bool(end) and int(end) % 100 == (year + 1) % 100
            if (year, split) not in out:
                out.append((year, split))
    return out


def competition_name(line: str, individual: bool = False) -> str:
    """The competition a bullet is about. A piped link's target is its standing name, so old and
    local labels ("UEFA Cup", "Prva HNL") come out as the competition they belong to."""
    head = re.split(r":(?![^\[]*\]\])", re.sub(r"<ref.*?(?:</ref>|/>)", "", line), maxsplit=1)[0]
    link = re.fullmatch(r"[*:\s']*\[\[([^|\]#]+)(?:#[^|\]]*)?(?:\|([^\]]*))?\]\][\s']*", head)
    label = plain(head).lstrip("*: ").replace("''", "").strip(" '")
    if not link or individual:
        return tidy(label)
    return tidy(re.sub(r"\s*\((?:football|association football|soccer|men|\d{4}[^)]*)\)$", "", plain(link[1])).strip()).replace("(women's football)", "(women)")


def tidy(name: str) -> str:
    """Without a count, year or "winner" that belongs to the season list: "Scottish Cup (3)"."""
    name = re.sub(r"\s*(?:\(\d+\)|:\s*\d{4}|\bwinners?)$", "", name.strip(), flags=re.I)
    return re.sub(r"^(?:18|19|20)\d\d\s+|[\s'–-]+$", "", name).strip()


def career_text(wikitext: str) -> str:
    """The infobox and the honours section: all of a page that the functions below read."""
    text = re.sub(r"<!--.*?-->", "", wikitext, flags=re.S)
    text = re.sub(r"<ref[^>/]*/\s*>", "", text)
    text = re.sub(r"<ref[^>]*>.*?</ref>", "", text, flags=re.S)
    m = HONOURS.search(text)
    section = m[0] + "\n" + NEXT_HEADING.split(text[m.end():], maxsplit=1)[0] if m else ""
    return f"{text[:12000]}\n{section}" if not m or m.start() > 12000 else f"{text[:m.start()]}\n{section}"


def honours(wikitext: str) -> list[tuple[str, str, list[tuple[int, bool]]]]:
    """[(club, national team or "Individual", competition or award, seasons)]."""
    text = re.sub(r"<!--.*?-->", "", wikitext, flags=re.S)
    text = re.sub(r"<ref[^>/]*/\s*>", "", text)
    text = re.sub(r"<ref[^>]*>.*?</ref>", "", text, flags=re.S)
    m = HONOURS.search(text)
    if not m:
        return []
    section = NEXT_HEADING.split(text[m.end():], maxsplit=1)[0]
    out, team, individual, skipping = [], None, False, False
    for raw in section.split("\n"):
        line = plain(raw).strip()
        if not line:
            continue
        heading = re.match(r"^=+\s*(.*?)\s*=+$", line)
        bold = None if heading else (re.match(r"^[;*]*\s*'{3,5}(.+?)'{3,5}\s*:?$", line) or re.match(r"^;\s*(.+?):?$", line))
        if heading or bold:
            title = re.sub(r"\s+", " ", (heading or bold)[1]).strip("' :")
            players = heading and re.search(r"^(player|club|international|as a player|senior|youth|playing|team)\b", title, re.I)
            if players or title.lower() in ("club", "clubs"):  # no telling which club
                team, individual, skipping = None, False, False
            elif INDIVIDUAL.search(title):
                team, individual, skipping = "Individual", True, False
            elif SKIP.search(title):
                skipping = True
            else:  # a club, or one more list of personal awards
                team, skipping = "Individual" if individual else title, False
            continue
        if skipping or not team or not line.startswith("*"):
            continue
        _, colon, rest = line.partition(":")
        name = competition_name(raw, individual)
        if not colon or not name or len(name) > 90 or NOT_WON.search(name) or NOT_WON.search(line.partition(":")[0]):
            continue
        seasons = won_years(rest)
        if seasons and (not individual or (AWARD.search(name) and not AWARD_NOISE.search(name))):
            out.append((team, name, seasons))
    return out


def club_career(wikitext: str) -> list[tuple[int, int | None, str, bool]]:
    """[(from year, to year or None while there, club, on loan)] from the infobox, senior clubs only."""
    box = wikitext[:12000]
    years = dict(re.findall(r"^\s*\|\s*years(\d+)\s*=\s*(.*)$", box, re.M))
    clubs = dict(re.findall(r"^\s*\|\s*clubs(\d+)\s*=\s*(.*)$", box, re.M))
    out = []
    for n in sorted(years, key=int):
        club = plain(clubs.get(n, "")).strip()
        span = re.match(r"^\s*((?:19|20)\d\d)\s*(-)?\s*((?:19|20)\d\d)?", plain(years[n]))
        if not club or not span:
            continue
        loan = "loan" in club.lower() or club.startswith("→")
        club = re.sub(r"\(.*?\)", "", club).replace("→", "").strip(" '")
        start = int(span[1])
        end = int(span[3]) if span[3] else (None if span[2] else start)
        if club:
            out.append((start, end, club, loan))
    return out


MONTHS = "january february march april may june july august september october november december".split()


def birth_date(wikitext: str) -> str | None:
    """ISO date from the infobox's birth date: a template, or written out."""
    m = re.search(r"\{\{\s*(?:birth[ -]date(?: and age)?|bda|dob)\b[^{}]*?\|\s*(\d{4})\s*\|\s*(\w+)\s*\|\s*(\d{1,2})",
                  wikitext, re.I)
    if m:
        y, month, d = m.groups()
    elif m := re.search(r"^\s*\|\s*birth_?date\s*=\s*(?:(\d{1,2}) )?([A-Z][a-z]+)(?: (\d{1,2}),)? (\d{4})\b", wikitext, re.M):
        y, month, d = m[4], m[2], m[1] or m[3]
    else:
        return None
    if month.lower() in MONTHS:
        month = MONTHS.index(month.lower()) + 1
    return f"{int(y):04d}-{int(month):02d}-{int(d):02d}" if d and str(month).isdigit() else None
