"""How good every player has been over time."""

from sqlalchemy import ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column

from fc_universe.database import Base


class PlayerRating(Base):
    """A player's rating on a day in the game. A sync only adds a row when the rating has changed
    since the last one, and the table has no row ids, so 20,000 players a sync stay small."""

    __tablename__ = "player_ratings"
    __table_args__ = {"sqlite_with_rowid": False}

    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), primary_key=True)
    date: Mapped[int] = mapped_column(Integer, primary_key=True)  # yyyymmdd
    overall: Mapped[int] = mapped_column(Integer, nullable=False)
    potential: Mapped[int | None] = mapped_column(Integer)
