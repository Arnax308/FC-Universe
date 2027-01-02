"""Season stats, reigning champions and the user's transfer ledger (mixed into ImportService).

EA's stats blocks always describe the season before the current one: they are written when a
season rolls over and stay untouched until the next rollover (a February 2026 save still lists
the 2024 Community Shield). So each sync files them under last season, and a career synced once
a season keeps every season. FC 26 stores each competition's top 20 per stat; FC 27 stores a
line for every player. The season being played is read from the competition engine instead
(_ingest_season_stats), and the blocks replace it once it is over.

League tables work differently: EA zeroes them for the whole season and only
previousyeartableposition says how the last one ended (see ImportService._import_club_stats).
Leagues on a calendar year can show live numbers, which _pick_season files.
"""

import logging
from collections import defaultdict
from datetime import datetime

from sqlalchemy import bindparam, insert, update

from fc_universe.models import (
    Club, ClubSeasonStats, Competition, CompetitionChampion, PlayerCompetitionStats, PlayerSeasonStats,
    Transfer,
)
from fc_universe.parser.managers import (
    STAT_ASSISTS, STAT_CLEAN_SHEETS, STAT_GOALS, STAT_RATING, STAT_REDS, STAT_YELLOWS,
)
from fc_universe.services.competitions import (
    ASSET_COMPETITIONS, INTERNATIONAL, SYNTHETIC_BASE, latest_edition, stale_holder, UNPLAYED_HOLDERS,
)

logger = logging.getLogger(__name__)

STAT_FIELDS = {
    STAT_GOALS: "goals", STAT_ASSISTS: "assists", STAT_CLEAN_SHEETS: "clean_sheets",
    STAT_YELLOWS: "yellow_cards", STAT_REDS: "red_cards",
}
COUNT_FIELDS = ("appearances", *STAT_FIELDS.values())
FREE_AGENTS_TEAM_ID = 111592


def game_date_from(raw: dict, fallback_year: int) -> int:
    """Today's in-game date (yyyymmdd): the newest persistent event, else the season start."""
    dates = [r.get("GHrs") for r in raw.get("gCOv", [])]  # persistent_events.eventdate
    dates = [d for d in dates if d and 20200101 <= d <= 21001231]
    return max(dates) if dates else fallback_year * 10000 + 701


def season_start_for_date(date: int) -> int:
    """Calendar year the season containing ``date`` started in (seasons roll over in July)."""
    year, month = date // 10000, date // 100 % 100
    return year if month >= 7 else year - 1


class CareerStatsMixin:
    # ------------------------------------------------------------------ attribution

    def _pick_season(self, has_cur: bool, continues_cur: bool, has_prev: bool, continues_prev: bool,
                     biggest: int):
        """(season_year, merge) for a snapshot, or (None, False) to drop it."""
        cur = self.current_year
        # Pre-season: the user hasn't kicked a ball, so a long run of games can only be last
        # season's (a few early qualifiers or an earlier-starting league can be new).
        if self.user_games_now == 0 and biggest > 8:
            return cur - 1, True
        if has_cur and continues_cur:
            return cur, True
        if has_prev:
            return (cur - 1, True) if continues_prev else (cur, False)
        # Before the user's first match of the season, whatever EA shows is last season's.
        if self.user_games_now == 0 or biggest > self.user_games_now + 2:
            return cur - 1, True
        return cur, False

    # ------------------------------------------------------------------ leaderboards

    def _board_competition(self, comp_obj: int, lines: list[dict]):
        """(Competition | None, name, type) for a compobjid, given its players' lines."""
        comp = self.compobj_to_comp.get(comp_obj)
        if comp:
            return comp, comp.name, comp.type
        # Unknown compobj: a league if its players' clubs are mostly in one league (promotion and
        # transfers move some) and the season is longer than a cup run.
        leagues = defaultdict(int)
        for line in lines:
            league = self.team_league.get(line["team_id"])
            if league:
                leagues[league.game_id] += 1
        if not leagues:
            return None, None, None
        league_id, hits = max(leagues.items(), key=lambda kv: kv[1])
        if hits < 0.65 * len(lines) or max(line["appearances"] or 0 for line in lines) < 15:
            return None, None, None
        comp = self.comps.get(league_id)
        self.compobj_to_comp[comp_obj] = comp
        return comp, comp.name, comp.type

    def _board_lines(self, boards: dict, player_stats: list[dict]) -> dict[int, list[dict]]:
        """{compobjid: [player line, ...]} from FC 27's full stats or FC 26's top-20 boards."""
        by_comp = defaultdict(list)
        for line in player_stats:
            by_comp[line["comp_obj_id"]].append(line)
        for comp_obj, cats in boards.items():
            players = {}
            for stat_type, entries in cats.items():
                for pid, apps, value in entries:
                    link = self.player_links.get(pid)
                    line = players.setdefault(pid, {
                        "player_id": pid, "team_id": link.get("mCXg") if link else None, "appearances": 0})
                    line["appearances"] = max(line["appearances"], apps)
                    if stat_type == STAT_RATING:
                        line["avg_rating"] = round(value / 100, 2)
                    elif stat_type in STAT_FIELDS:
                        line[STAT_FIELDS[stat_type]] = value
            by_comp[comp_obj] = list(players.values())
        return by_comp

    def _ingest_leaderboards(self, boards: dict, player_stats: list[dict] = ()) -> None:
        """Store EA's stats blocks as last season's per-competition player stats."""
        season = self.seasons.get(self.current_year - 1)
        by_comp = self._board_lines(boards, player_stats)
        if not season or not by_comp:
            return  # first season: the numbers are from before the career
        # FC 26 boards only know a player's club today; the season's own record is better.
        season_clubs = dict(self.db.query(PlayerSeasonStats.player_id, PlayerSeasonStats.club_id).filter(
            PlayerSeasonStats.season_id == season.id)) if boards else {}
        self._store_lines(season, by_comp, season_clubs, partial=bool(boards))

    def _ingest_season_stats(self, lines: list[dict], engine: dict) -> None:
        """This season's numbers so far, from the competition engine (parser/compengine.py)."""
        season = self.seasons.get(self.current_year)
        # Some competitions keep an old season around, and in the summer all of them do
        first_day = self.current_year * 10000 + 701
        live = {f["comp_obj_id"] for f in engine.get("fixtures", []) if f["date"] >= first_day}
        by_comp = defaultdict(list)
        for line in lines:
            if line["comp_obj_id"] in live:
                by_comp[line["comp_obj_id"]].append(line)
        if season and by_comp:
            self.db.query(PlayerCompetitionStats).filter(
                PlayerCompetitionStats.season_id == season.id).delete(synchronize_session=False)
            self._store_lines(season, by_comp, {})

    def _store_lines(self, season, by_comp: dict[int, list[dict]], season_clubs: dict[int, int],
                     partial: bool = False) -> None:
        """Replace a season's rows in the given competitions. ``partial`` lines (FC 26's top 20s)
        only correct the rows on file instead."""
        stats = PlayerCompetitionStats
        new_rows = []
        for comp_obj, lines in by_comp.items():
            comp, comp_name, comp_type = self._board_competition(comp_obj, lines)
            if not comp_name:
                continue
            merged = {}  # one line per player: someone who moved clubs mid-season has two
            for line in lines:
                player = self._players.get(line["player_id"])
                if not player:
                    continue
                values = {f: line.get(f) for f in COUNT_FIELDS}
                if player.position != "GK":
                    values["clean_sheets"] = None  # FC 27 credits outfielders too
                club = self.clubs.get(line["team_id"])
                club_id = season_clubs.get(player.id) or (club.id if club else None)
                apps, rating = values["appearances"] or 0, line.get("avg_rating")
                old = merged.get(player.id)
                if old is None:
                    merged[player.id] = {**values, "avg_rating": rating, "club_id": club_id, "_most": apps}
                    continue
                before = old["appearances"] or 0
                if rating and old["avg_rating"] and before + apps:
                    old["avg_rating"] = round((old["avg_rating"] * before + rating * apps) / (before + apps), 2)
                else:
                    old["avg_rating"] = old["avg_rating"] or rating
                for f in COUNT_FIELDS:
                    if values[f] is not None:
                        old[f] = (old[f] or 0) + values[f]
                if apps > old["_most"]:
                    old["club_id"], old["_most"] = club_id, apps
            if not merged:
                continue
            on_file = self.db.query(stats).filter(stats.season_id == season.id, stats.comp_obj_id == comp_obj)
            if partial:
                for row in on_file:
                    values = merged.pop(row.player_id, None) or {}
                    for field in (*COUNT_FIELDS, "avg_rating"):
                        if values.get(field) is not None:
                            setattr(row, field, values[field])
            else:
                on_file.delete(synchronize_session=False)
            for player_id, values in merged.items():
                values.pop("_most")
                new_rows.append(dict(
                    career_id=self.career.id, player_id=player_id, season_id=season.id, comp_obj_id=comp_obj,
                    competition_id=comp.id, competition_name=comp_name, competition_type=comp_type, **values))
        self.db.flush()
        if new_rows:  # FC 27 has ~15,000 of these, too many to add one object at a time
            self.db.execute(insert(PlayerCompetitionStats.__table__), new_rows)

    def _recompute_season_totals(self) -> None:
        """PlayerSeasonStats totals are the sum of the player's competition lines."""
        career = self.career
        season_ids = [s.id for s in self.seasons.values()]
        self.db.query(PlayerSeasonStats).filter(PlayerSeasonStats.season_id.in_(season_ids)).update(
            {f: None for f in COUNT_FIELDS} | {"avg_rating": None}, synchronize_session=False)
        totals = defaultdict(lambda: {"club_id": None, "apps_for_club": -1, "rating_w": 0.0, "rating_n": 0,
                                      **{f: None for f in COUNT_FIELDS}})
        stats = PlayerCompetitionStats
        columns = [getattr(stats, c) for c in
                   ("player_id", "season_id", "club_id", "avg_rating", *COUNT_FIELDS)]
        for player_id, season_id, club_id, rating, *counts in self.db.query(*columns).filter(
                stats.career_id == career.id):
            t, apps = totals[(player_id, season_id)], counts[0]
            for f, v in zip(COUNT_FIELDS, counts):
                if v is not None:
                    t[f] = (t[f] or 0) + v
            if rating and apps:
                t["rating_w"] += rating * apps
                t["rating_n"] += apps
            if club_id and (apps or 0) > t["apps_for_club"]:
                t["club_id"], t["apps_for_club"] = club_id, apps or 0
        if not totals:
            return
        existing = {
            (player_id, season_id): row_id for row_id, player_id, season_id in self.db.query(
                PlayerSeasonStats.id, PlayerSeasonStats.player_id, PlayerSeasonStats.season_id,
            ).filter(PlayerSeasonStats.season_id.in_({s for _, s in totals}))
        }
        new_rows, updates = [], []
        for (player_id, season_id), t in totals.items():
            values = {f: t[f] for f in COUNT_FIELDS}
            values["avg_rating"] = round(t["rating_w"] / t["rating_n"], 2) if t["rating_n"] else None
            row_id = existing.get((player_id, season_id))
            if row_id:
                updates.append({"row_id": row_id, **values})
            else:
                new_rows.append({"player_id": player_id, "season_id": season_id, "club_id": t["club_id"], **values})
        if updates:
            table = PlayerSeasonStats.__table__
            self.db.execute(update(table).where(table.c.id == bindparam("row_id")).values(
                {c: bindparam(c) for c in (*COUNT_FIELDS, "avg_rating")}), updates)
        if new_rows:
            self.db.execute(insert(PlayerSeasonStats.__table__), new_rows)

    # ------------------------------------------------------------------ league tables

    def _attribute_standings(self, league_rows: dict[int, list[dict]]) -> dict[int, int]:
        """{league_id: season_year} for each league table in the save."""
        cur, prev = self.seasons.get(self.current_year), self.seasons.get(self.current_year - 1)
        stored = defaultdict(dict)  # (season_id, competition_id) -> {club_id: matches_played}
        ids = [s.id for s in (cur, prev) if s]
        for cs in self.db.query(ClubSeasonStats).filter(ClubSeasonStats.season_id.in_(ids)):
            stored[(cs.season_id, cs.competition_id)][cs.club_id] = cs.matches_played or 0
        out = {}
        for league_id, rows in league_rows.items():
            comp = self.comps.get(league_id)
            played = {}
            for s in rows:
                club = self.clubs.get(s.get("mCXg"))
                if club:  # W + D + L (nummatchesplayed goes stale between seasons)
                    played[club.id] = sum((s.get(k) or 0) for k in ("oxHc", "txAm", "HjBw", "vmpt", "oQGq", "QMes"))

            def continues(old: dict) -> bool:
                common = [c for c in played if c in old]
                return bool(common) and all(played[c] >= old[c] for c in common)

            cur_rows = stored.get((cur.id, comp.id), {}) if cur and comp else {}
            prev_rows = stored.get((prev.id, comp.id), {}) if prev and comp else {}
            year, _ = self._pick_season(bool(cur_rows), continues(cur_rows), bool(prev_rows),
                                        continues(prev_rows), max(played.values(), default=0))
            out[league_id] = year
        return out

    # ------------------------------------------------------------------ champions

    def _synthetic_comp(self, asset: int, name: str, c_type: str) -> Competition:
        game_id = SYNTHETIC_BASE + asset
        comp = self.comps.get(game_id)
        if not comp:
            comp = Competition(career_id=self.career.id, game_id=game_id, name=name, type=c_type)
            self.db.add(comp)
            self.db.flush()
            self.comps[game_id] = comp
        if not comp.is_renamed:
            comp.name = name
        comp.type = c_type
        return comp

    def _import_champions(self, raw: dict) -> None:
        """Reigning champions (competition.competitionchampionid) -> trophies.

        EA updates club champions when the season rolls over, so they are last season's winners. International tournaments run on fixed cycles; the edition is
        the latest one whose final has been played.
        """
        career = self.career
        snapshots = {s.competition_game_id: s for s in self.db.query(CompetitionChampion).filter(
            CompetitionChampion.career_id == career.id)}
        league_ids = {c.game_id for c in self.comps.values() if c.type == "league"}
        asset_comp = {asset: self.comps.get(cobj) for cobj, asset in self.compobj_assets.items()}
        date = self.game_date
        club_season = self.seasons.get(self.current_year - 1)

        for row in raw.get("FMpz", []):
            asset, champ_gid = row.get("LhXN"), row.get("BcJx")  # competitionid, competitionchampionid
            if asset is None or champ_gid is None or champ_gid < 0:
                continue
            club = self.clubs.get(champ_gid)
            snap = snapshots.get(asset)
            changed = snap is None or snap.champion_team_game_id != champ_gid
            if not snap:
                snap = CompetitionChampion(career_id=career.id, competition_game_id=asset)
                self.db.add(snap)
                snapshots[asset] = snap
            previous_champion, previous_date = snap.champion_team_game_id, snap.observed_date
            snap.champion_team_game_id, snap.observed_date = champ_gid, date
            if not club:
                continue

            if asset in INTERNATIONAL:
                name, *_rest = INTERNATIONAL[asset]
                stale_default = stale_holder(asset, self.edition.key)
                edition = latest_edition(asset, date)
                season = self.seasons.get(edition - 1) if edition else None
                if not season:
                    continue
                final = edition * 10000 + INTERNATIONAL[asset][3][0] * 100 + INTERNATIONAL[asset][3][1]
                # A champion seen before this edition's final is the previous holder; EA's fresh
                # save also carries stale holders, which only count once they change hands.
                proven = changed and previous_date is not None and previous_date < final \
                    and previous_champion != champ_gid
                if champ_gid == stale_default and not proven:
                    continue
                comp = self._synthetic_comp(asset, name, "international")
                self.trophy(comp, club, season, is_user_club=False, major=True)
                continue

            if not club_season:
                continue
            if asset in league_ids:
                comp = self.comps.get(asset)
                if "rest of world" in (comp.name or "").lower():
                    continue  # EA's holding pen for unattached clubs, not a real league
            elif asset in ASSET_COMPETITIONS:
                comp = asset_comp.get(asset) or self._synthetic_comp(asset, *ASSET_COMPETITIONS[asset])
            elif champ_gid == UNPLAYED_HOLDERS.get(asset):
                continue  # still the holder every new career starts with: nobody plays for it
            else:
                # Smaller cups and anything a mod adds: the save has no name for it, only a number
                # and a winner. The user can name it, and that name is kept.
                comp = self._synthetic_comp(asset, f"Competition {asset}", "cup")
            self.trophy(comp, club, club_season, is_user_club=champ_gid in self.managed_team_game_ids)

    # ------------------------------------------------------------------ transfers

    def _user_club_for_year(self, year: int) -> Club | None:
        number = year - self.base_year + 1
        best = None
        for h in self.history_rows:
            if h.get("vojK") == number and (best is None or (h.get("NJUU") or 0) > (best.get("NJUU") or 0)):
                best = h
        if best and best.get("mCXg") in self.clubs:
            return self.clubs[best["mCXg"]]
        return self.clubs.get(self.career.team_id)

    def _import_transfer_ledger(self, ledger: list[dict]) -> None:
        """The user club's own signings and sales, with real fees and dates."""
        from fc_universe.services.import_service import player_display_name

        career = self.career
        existing = {
            (t.player_id, t.season_id): t for t in self.db.query(Transfer).filter(Transfer.career_id == career.id)
        }
        for r in ledger:
            player = self._players.get(r["player_id"])
            other = self.clubs.get(r["team_id"])
            if not player or not other:
                continue
            if r["fee"] < 100_000 and other.game_id != FREE_AGENTS_TEAM_ID:
                continue
            year = season_start_for_date(r["date"])
            season = self.seasons.get(year)
            user = self._user_club_for_year(year)
            if not season or not user or user.id == other.id:
                continue
            src, dst = (other, user) if r["direction"] == "in" else (user, other)
            t_type = "free" if src.game_id == FREE_AGENTS_TEAM_ID or not r["fee"] else "buy"
            t = existing.get((player.id, season.id))
            if t and {t.from_club_id, t.to_club_id} == {src.id, dst.id}:
                if not t.fee and r["fee"]:
                    t.fee = float(r["fee"])
                continue
            t = Transfer(career_id=career.id, season_id=season.id, player_id=player.id,
                         from_club_id=src.id, to_club_id=dst.id, fee=float(r["fee"]), type=t_type,
                         created_at=datetime(r["date"] // 10000, r["date"] // 100 % 100, r["date"] % 100))
            self.db.add(t)
            existing[(player.id, season.id)] = t
            name = player_display_name(player)
            fee = f" for €{r['fee'] / 1e6:.1f}M" if r["fee"] else ""
            desc = (f"{name} completes a move from {src.name} to {dst.name}{fee}." if t_type == "buy"
                    else f"{name} signs for {dst.name} as a free agent.")
            self._add_event(
                f"transfer:{player.game_id}:{src.id}:{dst.id}:{year}",
                season_id=season.id, event_type="transfer", description=desc,
                related_player_id=player.id, related_club_id=dst.id, gender=player.gender or 0,
            )
