"""Import and read the competition engine's fixtures and tables (see parser/compengine.py)."""

from collections import defaultdict

from sqlalchemy import insert
from sqlalchemy.orm import Session

from fc_universe.models import ClubSeasonStats, CompetitionFixture, CompetitionTableRow, Season

# UEFA club competitions by asset id, strongest first
EUROPE = {223: "UEFA Champions League", 224: "UEFA Europa League", 226: "UEFA Conference League",
          227: "UEFA Women's Champions League"}


def rank(rows: list[dict]) -> list[dict]:
    """Table order: points, goal difference, goals scored, wins."""
    return sorted(rows, key=lambda r: (-r["points"], r["goals_against"] - r["goals_for"], -r["goals_for"], -r["wins"]))


class FixturesMixin:
    """Mixed into ImportService."""

    def _engine_competitions(self, engine: dict) -> None:
        """Name every competition from the engine's own codes ("C223") instead of our lists."""
        from fc_universe.services.competitions import ASSET_COMPETITIONS

        for comp_obj, asset in engine.get("competitions", {}).items():
            if asset in ASSET_COMPETITIONS:
                self.compobj_assets[comp_obj] = asset
                if comp_obj not in self.compobj_to_comp:
                    self.compobj_to_comp[comp_obj] = self._synthetic_comp(asset, *ASSET_COMPETITIONS[asset])
            elif asset in self.comps and self.comps[asset].type == "league":
                self.compobj_to_comp[comp_obj] = self.comps[asset]

    def _import_engine(self, engine: dict) -> None:
        """Replace the current season's fixtures and tables with what the save holds now."""
        season = self.seasons[self.current_year]
        first_day = self.current_year * 10000 + 701
        by_comp = defaultdict(list)
        for f in engine.get("fixtures", []):
            if f["comp_obj_id"] in self.compobj_to_comp:
                by_comp[f["comp_obj_id"]].append(f)
        # Competitions the game no longer simulates keep an old season's fixtures around
        by_comp = {c: fs for c, fs in by_comp.items() if max(f["date"] for f in fs) >= first_day}
        if not by_comp:
            return
        fixtures = []
        for comp_obj, fs in by_comp.items():
            comp = self.compobj_to_comp[comp_obj]
            for f in fs:
                home, away = self.clubs.get(f["home_team_id"]), self.clubs.get(f["away_team_id"])
                if not home or not away or f["date"] < self.current_year * 10000 + 101:
                    continue
                fixtures.append(dict(
                    career_id=self.career.id, season_id=season.id, competition_id=comp.id,
                    home_club_id=home.id, away_club_id=away.id,
                    **{k: f[k] for k in ("comp_obj_id", "stage_id", "stage", "group", "matchday", "date", "time",
                                         "home_goals", "away_goals", "home_pens", "away_pens", "status")}))
        groups = defaultdict(list)
        for r in engine.get("tables", []):
            if r["comp_obj_id"] in by_comp and r["team_id"] in self.clubs:
                groups[(r["comp_obj_id"], r["stage_id"], r["group"])].append(r)
        tables = []
        for (comp_obj, *_), rows in groups.items():
            for position, r in enumerate(rank(rows), 1):
                tables.append(dict(
                    career_id=self.career.id, season_id=season.id, competition_id=self.compobj_to_comp[comp_obj].id,
                    club_id=self.clubs[r["team_id"]].id, position=position,
                    **{k: r[k] for k in ("comp_obj_id", "stage_id", "stage", "group", "wins", "draws", "losses",
                                         "goals_for", "goals_against", "points")}))
        for model, new in ((CompetitionFixture, fixtures), (CompetitionTableRow, tables)):
            self.db.query(model).filter(model.career_id == self.career.id, model.season_id == season.id).delete(
                synchronize_session=False)
            if new:
                self.db.execute(insert(model), new)
        self._live_league_tables(tables, season)

    def _live_league_tables(self, tables: list[dict], season: Season) -> None:
        """leagueteamlinks is blank all season, so the engine's league tables fill club seasons."""
        leagues = {c.id for c in self.comps.values() if c.type == "league"}
        biggest = {}  # club -> its row in the league stage with the most games
        for r in tables:
            played = r["wins"] + r["draws"] + r["losses"]
            old = biggest.get(r["club_id"])
            if r["competition_id"] in leagues and played and (old is None or played > old[0]):
                biggest[r["club_id"]] = (played, r)
        existing = {s.club_id: s for s in self.db.query(ClubSeasonStats).filter(ClubSeasonStats.season_id == season.id)}
        for club_id, (played, r) in biggest.items():
            stats = existing.get(club_id)
            if not stats:
                stats = ClubSeasonStats(club_id=club_id, season_id=season.id)
                self.db.add(stats)
            stats.competition_id, stats.position, stats.matches_played = r["competition_id"], r["position"], played
            for k in ("wins", "draws", "losses", "goals_for", "goals_against", "points"):
                setattr(stats, k, r[k])


def winner(f) -> str | None:
    """"home", "away" or None for a draw (or a match still to play)."""
    if f.status is None:
        return None
    a, b = (f.home_pens, f.away_pens) if f.status == "PEN" else (f.home_goals, f.away_goals)
    return None if a == b else ("home" if a > b else "away")


# Teams in a European league phase -> (last place going straight through, last place in the play-offs)
LEAGUE_PHASE_ZONES = {36: (8, 24), 18: (4, 12)}


def ordinal(n: int) -> str:
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def tie_won(matches: list, club_id: int) -> bool | None:
    """Did the club win a knockout tie of one or two legs? None if it can't be told."""
    mine = theirs = 0
    for f in matches:
        a, b = (f.home_goals, f.away_goals) if f.home_club_id == club_id else (f.away_goals, f.home_goals)
        mine, theirs = mine + a, theirs + b
    if mine != theirs:
        return mine > theirs
    decider = winner(matches[-1])
    return None if decider is None else decider == ("home" if matches[-1].home_club_id == club_id else "away")


def campaign_verdict(matches: list, club_id: int, table: tuple[int, int] | None, champion: bool) -> tuple[str, str]:
    """(how the club's campaign went or stands, "won" | "in" | "out"), from its matches in date
    order and its (position, teams) in the latest league phase."""
    if champion:
        return "Winners", "won"
    done = [f for f in matches if f.status]
    ahead = next((f for f in matches if not f.status), None)
    if not done:
        return f"Starts in the {matches[0].stage.lower()}", "in"
    last = done[-1]
    if ahead:
        if table and ahead.stage == last.stage and last.stage == "League phase":
            return f"{ordinal(table[0])} in the league phase so far", "in"
        return f"Into the {ahead.stage.lower()}", "in"
    if last.stage == "League phase":
        if not table:
            return "Played the league phase", "out"
        position, teams = table
        through, playoffs = LEAGUE_PHASE_ZONES.get(teams, (0, 0))
        place = f"{ordinal(position)} in the league phase"
        if position <= through:
            return f"{place}, straight to the last {2 * through}", "in"
        if position <= playoffs:
            return f"{place}, into the play-offs", "in"
        return f"Out: {place}", "out"
    stage = last.stage.lower() if last.stage.startswith("Round ") and last.stage[6:].isdigit() else f"the {last.stage.lower()}"
    won = tie_won([f for f in done if f.stage_id == last.stage_id], club_id)
    if last.stage == "Final":
        return ("Winners", "won") if won else ("Runners-up", "out")
    return (f"Won in {stage}", "in") if won else (f"Knocked out in {stage}", "out")


def club_campaigns(db: Session, career_id: int, club_id: int, competition_ids: set[int]) -> list[dict]:
    """The club's record and furthest round in each of the given competitions, per season."""
    rows = (
        db.query(CompetitionFixture, Season.year)
        .join(Season, Season.id == CompetitionFixture.season_id)
        .filter(CompetitionFixture.career_id == career_id, CompetitionFixture.competition_id.in_(competition_ids),
                (CompetitionFixture.home_club_id == club_id) | (CompetitionFixture.away_club_id == club_id))
        .order_by(CompetitionFixture.date).all()
    )
    out = defaultdict(lambda: dict(played=0, wins=0, draws=0, losses=0, goals_for=0, goals_against=0, fixtures=[]))
    for f, year in rows:
        c = out[(year, f.competition_id)]
        c["fixtures"].append(f)
        if f.status is None:
            continue
        mine, theirs = ((f.home_goals, f.away_goals) if f.home_club_id == club_id else (f.away_goals, f.home_goals))
        c["played"] += 1
        c["wins" if mine > theirs else "draws" if mine == theirs else "losses"] += 1
        c["goals_for"] += mine
        c["goals_against"] += theirs
    return [{"season_year": y, "competition_id": c, **v} for (y, c), v in sorted(out.items(), key=lambda kv: -kv[0][0])]
