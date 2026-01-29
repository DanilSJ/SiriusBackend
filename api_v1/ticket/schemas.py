from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, ConfigDict, Field, validator


class TicketCreateSchema(BaseModel):
    """Схема для создания билета"""
    name: str = Field(..., min_length=1, max_length=255, description="Название билета/маршрута")
    start: datetime = Field(..., description="Время отправления")
    end: datetime = Field(..., description="Время прибытия")
    date: datetime = Field(..., description="Дата поездки")
    seats: int = Field(..., gt=0, le=1000, description="Количество мест")
    price: int = Field(..., gt=0, description="Цена за одно место")

    @validator('end')
    def end_after_start(cls, v, values):
        if 'start' in values and v <= values['start']:
            raise ValueError('Время прибытия должно быть позже времени отправления')
        return v

    @validator('date')
    def date_not_in_past(cls, v):
        if v.date() < datetime.now().date():
            raise ValueError('Дата поездки не может быть в прошлом')
        return v


class TicketResponseSchema(BaseModel):
    """Схема ответа при создании билета"""
    id: int
    name: str
    start: datetime
    end: datetime
    date: datetime
    seats: int
    price: int
    created_seats: int
    model_config = ConfigDict(from_attributes=True)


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
    """Схема для одной покупки (используется в purchase поле)"""
    id: int
    name: str
    start: datetime
    end: datetime
    date: datetime
    price: int
    buy_date: datetime
    ip_address: str
    ticket_id: int
    purchased_seats: List["SeatSchema"] = Field(list)
    ticket_token: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)


class PaymentStatusSchema(BaseModel):
    payment_id: str
    status: str
    paid: bool
    amount: Dict[str, Any]
    metadata: Dict[str, Any]
    created_at: datetime


class DirectPurchaseResponseSchema(BaseModel):
    """Основная схема ответа для /buy/ и /buy-direct/"""
    requires_payment: bool
    purchase: Optional[BuyTicketResponseSchema] = None
    payment_data: Optional[PaymentInitSchema] = None
    message: str


class PaymentSystemStatusSchema(BaseModel):
    payment_enabled: bool
    yookassa_test_mode: Optional[bool] = None
    message: str