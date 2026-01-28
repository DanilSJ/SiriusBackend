from datetime import datetime
from sqlalchemy import String, Integer, DateTime
from sqlalchemy.orm import Mapped, mapped_column
from .base import Base


class Transaction(Base):
    name: Mapped[str] = mapped_column(String)
