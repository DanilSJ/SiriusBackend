from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, ConfigDict, Field


class TicketSchema(BaseModel):
    id: int
    name: str
    start: datetime
    end: datetime
    date: datetime
    seats: int
    price: int
    model_config = ConfigDict(from_attributes=True)


class SeatSchema(BaseModel):
    id: int
    number: int
    purchased: bool
    ticket_id: int
    buy_ticket_id: Optional[int] = None
    model_config = ConfigDict(from_attributes=True)


class BuyTicketRequestSchema(BaseModel):
    seat_numbers: List[int] = Field(..., min_length=1, description="Номера мест для покупки")


class PaymentInitSchema(BaseModel):
    id: str
    status: str
    amount: Dict[str, Any]
    confirmation: Dict[str, Any]
    created_at: datetime
    description: str
    metadata: Dict[str, Any]
    requires_payment: bool = True


class BuyTicketResponseSchema(BaseModel):
    id: int
    name: str
    start: datetime
    end: datetime
    date: datetime
    price: int
    buy_date: datetime
    ip_address: str
    ticket_id: int
    purchased_seats: List[SeatSchema]
    model_config = ConfigDict(from_attributes=True)


class PaymentStatusSchema(BaseModel):
    payment_id: str
    status: str
    paid: bool
    amount: Dict[str, Any]
    metadata: Dict[str, Any]
    created_at: datetime


class DirectPurchaseResponseSchema(BaseModel):
    requires_payment: bool
    purchase: Optional[BuyTicketResponseSchema] = None
    payment_data: Optional[PaymentInitSchema] = None
    message: str


class PaymentSystemStatusSchema(BaseModel):
    payment_enabled: bool
    yookassa_test_mode: Optional[bool] = None
    message: str