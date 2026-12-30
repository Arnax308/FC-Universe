"""Players the user is keeping an eye on."""

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from fc_universe.database import Base


class ShortlistEntry(Base):
    """A starred player. ``history`` starts with how they were that day and gets a line whenever a
    sync finds their rating or club changed."""

    __tablename__ = "shortlist_entries"
    __table_args__ = (UniqueConstraint("career_id", "player_id"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    career_id: Mapped[int] = mapped_column(ForeignKey("careers.id"), nullable=False, index=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), nullable=False)
    history: Mapped[list] = mapped_column(JSON, nullable=False)  # [{date, overall, potential, club_id}]
    honours: Mapped[list] = mapped_column(JSON, nullable=False)  # career honours already won by then
    season_year: Mapped[int | None] = mapped_column(Integer)
    # Unstarred players are kept until the next sync, so a slip of the finger loses nothing
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
