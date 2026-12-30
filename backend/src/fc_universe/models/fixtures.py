"""Fixtures, results and tables of every competition the game simulates, season by season."""

from sqlalchemy import ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from fc_universe.database import Base


class CompetitionFixture(Base):
    """One match. The save only holds the season in progress; earlier seasons stay as last synced."""

    __tablename__ = "competition_fixtures"
    __table_args__ = (Index("ix_fixture_career_season", "career_id", "season_id", "comp_obj_id"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    career_id: Mapped[int] = mapped_column(ForeignKey("careers.id"), nullable=False)
    season_id: Mapped[int] = mapped_column(ForeignKey("seasons.id"), nullable=False)
    competition_id: Mapped[int] = mapped_column(ForeignKey("competitions.id"), nullable=False)
    comp_obj_id: Mapped[int] = mapped_column(Integer, nullable=False)
    stage_id: Mapped[int] = mapped_column(Integer, nullable=False)  # orders the rounds
    stage: Mapped[str] = mapped_column(String(60), nullable=False)
    group: Mapped[str | None] = mapped_column(String(10))
    matchday: Mapped[int | None] = mapped_column(Integer)
    date: Mapped[int] = mapped_column(Integer, nullable=False)  # in-game yyyymmdd
    time: Mapped[int | None] = mapped_column(Integer)  # hhmm
    home_club_id: Mapped[int] = mapped_column(ForeignKey("clubs.id"), nullable=False, index=True)
    away_club_id: Mapped[int] = mapped_column(ForeignKey("clubs.id"), nullable=False, index=True)
    home_goals: Mapped[int | None] = mapped_column(Integer)
    away_goals: Mapped[int | None] = mapped_column(Integer)
    home_pens: Mapped[int | None] = mapped_column(Integer)
    away_pens: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str | None] = mapped_column(String(3))  # FT, AET, PEN; None = still to play


class CompetitionTableRow(Base):
    """A club's row in a league table, league phase or group."""

    __tablename__ = "competition_table_rows"
    __table_args__ = (Index("ix_table_career_season", "career_id", "season_id", "comp_obj_id"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    career_id: Mapped[int] = mapped_column(ForeignKey("careers.id"), nullable=False)
    season_id: Mapped[int] = mapped_column(ForeignKey("seasons.id"), nullable=False)
    competition_id: Mapped[int] = mapped_column(ForeignKey("competitions.id"), nullable=False)
    comp_obj_id: Mapped[int] = mapped_column(Integer, nullable=False)
    stage_id: Mapped[int] = mapped_column(Integer, nullable=False)
    stage: Mapped[str] = mapped_column(String(60), nullable=False)
    group: Mapped[str | None] = mapped_column(String(10))
    club_id: Mapped[int] = mapped_column(ForeignKey("clubs.id"), nullable=False, index=True)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    wins: Mapped[int] = mapped_column(Integer, nullable=False)
    draws: Mapped[int] = mapped_column(Integer, nullable=False)
    losses: Mapped[int] = mapped_column(Integer, nullable=False)
    goals_for: Mapped[int] = mapped_column(Integer, nullable=False)
    goals_against: Mapped[int] = mapped_column(Integer, nullable=False)
    points: Mapped[int] = mapped_column(Integer, nullable=False)
