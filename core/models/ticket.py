from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import String, Integer, DateTime, ForeignKey, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .base import Base


class Ticket(Base):
    name: Mapped[str] = mapped_column(String)

    start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    date: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    create_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc)
    )

    seats: Mapped[int] = mapped_column(Integer)
    price: Mapped[int] = mapped_column(Integer)

    seat_objects: Mapped[list["Seat"]] = relationship(
        "Seat",
        back_populates="ticket",
        cascade="all, delete-orphan"
    )


class BuyTicket(Base):
    name: Mapped[str] = mapped_column(String)

    start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    date: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    price: Mapped[int] = mapped_column(Integer)

    buy_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc)
    )
    ip_address: Mapped[str] = mapped_column(String)
    ticket_id: Mapped[int] = mapped_column(Integer)
    ticket_token: Mapped[Optional[str]] = mapped_column(String, unique=True, nullable=True)

    purchased_seats: Mapped[list["Seat"]] = relationship(
        "Seat",
        back_populates="buy_ticket",
        cascade="all, delete-orphan"
    )


class Seat(Base):
    number: Mapped[int] = mapped_column(Integer)
    purchased: Mapped[bool] = mapped_column(Boolean, default=False)

    ticket_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey('tickets.id', ondelete="CASCADE")
    )

    buy_ticket_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey('buytickets.id', ondelete="SET NULL"),
        nullable=True
    )

    ticket: Mapped["Ticket"] = relationship(
        "Ticket",
        back_populates="seat_objects"
    )

    buy_ticket: Mapped[Optional["BuyTicket"]] = relationship(
        "BuyTicket",
        back_populates="purchased_seats"
    )