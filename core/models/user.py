from sqlalchemy import String, Boolean, LargeBinary
from sqlalchemy.orm import Mapped, mapped_column
from .base import Base


class User(Base):
    name: Mapped[str] = mapped_column(String)
    password: Mapped[bytes] = mapped_column(LargeBinary)
    admin: Mapped[bool] = mapped_column(Boolean, default=False)