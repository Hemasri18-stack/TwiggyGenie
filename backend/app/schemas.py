from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class EvalTokenRequest(BaseModel):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"]
    allergens: list[str] = Field(default_factory=list, max_length=50)
    city: str = Field(min_length=1, max_length=100)
    budget: int = Field(ge=0, le=100000)


class EvalTokenResponse(BaseModel):
    token: str


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class RestaurantOut(ORMModel):
    id: str
    name: str
    city: str
    cuisine: str
    description: str
    lat: float
    lng: float
    rating: float
    open_hours: str
    is_open: bool
    price_band: int


class DishOut(ORMModel):
    id: str
    restaurant_id: str
    name: str
    veg_type: Literal["veg", "egg", "nonveg"]
    jain_friendly: bool
    spice_level: int
    allergens: list[str] | None
    price: Decimal
    prep_minutes: int
    rating: float


class Page(BaseModel):
    items: list
    total: int
    limit: int
    offset: int


class AddCartItem(BaseModel):
    dish_id: str
    quantity: int = Field(ge=1, le=99)


class QuantityUpdate(BaseModel):
    quantity: int = Field(ge=1, le=99)


class CartLine(BaseModel):
    dish_id: str
    name: str
    quantity: int
    unit_price: Decimal
    subtotal: Decimal


class CartOut(BaseModel):
    restaurant_id: str | None
    items: list[CartLine]
    subtotal: Decimal
    fees: Decimal
    total: Decimal


class DeliveryLocation(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)


class OrderCreate(BaseModel):
    delivery: DeliveryLocation | None = None
    idempotency_key: str | None = Field(default=None, max_length=100)
    confirmation_id: str = Field(min_length=32, max_length=100)


class OrderLine(BaseModel):
    dish_id: str
    name: str
    quantity: int
    unit_price: Decimal
    subtotal: Decimal


class OrderOut(BaseModel):
    id: str
    status: str
    restaurant_id: str
    items: list[OrderLine]
    subtotal: Decimal
    fees: Decimal
    total: Decimal
    prep_minutes: int
    travel_minutes: int
    eta_minutes: int
    created_at: datetime

