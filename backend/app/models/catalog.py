from sqlalchemy import Boolean, CheckConstraint, Float, ForeignKey, Integer, JSON, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from decimal import Decimal

from app.database.base import Base


class Restaurant(Base):
    __tablename__ = "restaurants"
    __table_args__ = (CheckConstraint("rating >= 0 AND rating <= 5"),
                      CheckConstraint("price_band >= 1 AND price_band <= 4"),
                      CheckConstraint("lat >= -90 AND lat <= 90"),
                      CheckConstraint("lng >= -180 AND lng <= 180"))
    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    city: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    cuisine: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    rating: Mapped[float] = mapped_column(Float, nullable=False)
    open_hours: Mapped[str] = mapped_column(String(100), nullable=False)
    is_open: Mapped[bool] = mapped_column(Boolean, nullable=False, index=True)
    price_band: Mapped[int] = mapped_column(Integer, nullable=False)
    dishes: Mapped[list["Dish"]] = relationship(back_populates="restaurant", cascade="all, delete-orphan")


class Dish(Base):
    __tablename__ = "dishes"
    __table_args__ = (CheckConstraint("price > 0"), CheckConstraint("prep_minutes > 0"),
                      CheckConstraint("spice_level >= 0 AND spice_level <= 5"),
                      CheckConstraint("rating >= 0 AND rating <= 5"))
    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    veg_type: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    jain_friendly: Mapped[bool] = mapped_column(Boolean, nullable=False, index=True)
    spice_level: Mapped[int] = mapped_column(Integer, nullable=False)
    allergens: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    prep_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    rating: Mapped[float] = mapped_column(Float, nullable=False)
    restaurant: Mapped[Restaurant] = relationship(back_populates="dishes")
