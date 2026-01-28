from datetime import datetime
from sqlalchemy import String, Integer, DateTime
from sqlalchemy.orm import Mapped, mapped_column
from .base import Base


class BuyTicket(Base):
    name: Mapped[str] = mapped_column(String)

    start: Mapped[datetime] = mapped_column(DateTime)
    end: Mapped[datetime] = mapped_column(DateTime)
    date: Mapped[datetime] = mapped_column(DateTime)

    seats: Mapped[int] = mapped_column(Integer)
    price: Mapped[int] = mapped_column(Integer)

    buy_date: Mapped[datetime] = mapped_column(DateTime)
    ip_address: Mapped[str] = mapped_column(String)