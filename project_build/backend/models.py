"""The five tables from gameplan 6.1 (plus expenses.item, the thing bought)."""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, Numeric, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from db import Base

MONEY = Numeric(12, 2)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str | None] = mapped_column(String(50))
    language: Mapped[str] = mapped_column(String(5), default="en-IN")
    speech_rate: Mapped[float] = mapped_column(Float, default=0.85)
    text_size: Mapped[str] = mapped_column(String(12), default="large")
    reminder_day: Mapped[int | None] = mapped_column(Integer)
    reminder_last_shown: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Person(Base):
    __tablename__ = "people"
    __table_args__ = (UniqueConstraint("user_id", "name"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(50))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Expense(Base):
    __tablename__ = "expenses"
    __table_args__ = (UniqueConstraint("user_id", "client_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    client_id: Mapped[str | None] = mapped_column(String(36))
    amount: Mapped[Decimal] = mapped_column(MONEY)
    my_share: Mapped[Decimal] = mapped_column(MONEY)
    category: Mapped[str] = mapped_column(String(10))
    item: Mapped[str | None] = mapped_column(String(60))
    shop: Mapped[str | None] = mapped_column(String(60))
    person_id: Mapped[int | None] = mapped_column(ForeignKey("people.id", ondelete="CASCADE"))
    paid_by: Mapped[str] = mapped_column(String(4), default="me")
    split: Mapped[str] = mapped_column(String(5), default="none")
    spent_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    lat: Mapped[float | None] = mapped_column(Float)
    lng: Mapped[float | None] = mapped_column(Float)
    spoken_text: Mapped[str | None] = mapped_column(String(500))
    input_method: Mapped[str] = mapped_column(String(5), default="touch")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Settlement(Base):
    __tablename__ = "settlements"
    __table_args__ = (UniqueConstraint("user_id", "client_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    client_id: Mapped[str | None] = mapped_column(String(36))
    person_id: Mapped[int] = mapped_column(ForeignKey("people.id", ondelete="CASCADE"))
    amount: Mapped[Decimal] = mapped_column(MONEY)
    direction: Mapped[str] = mapped_column(String(12))
    item: Mapped[str | None] = mapped_column(String(60))  # the reason: "for dinner"
    settled_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    spoken_text: Mapped[str | None] = mapped_column(String(500))
    input_method: Mapped[str] = mapped_column(String(5), default="touch")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class HelperLink(Base):
    __tablename__ = "helper_links"
    token: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
