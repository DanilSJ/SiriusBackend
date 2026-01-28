from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List

from core.models import db_helper
from core.config import settings
from . import schemas
from . import crud

router = APIRouter(tags=["Tickets"])


@router.get("/{ticket_id}/", response_model=schemas.TicketSchema)
async def get_ticket_by_id(
        ticket_id: int,
        session: AsyncSession = Depends(db_helper.scoped_session_dependency),
):
    """Получить информацию о билете по ID"""
    result = await crud.get_ticket(session, ticket_id)
    if not result:
        raise HTTPException(status_code=404)
    return result


@router.get("/{ticket_id}/available-seats/", response_model=List[schemas.SeatSchema])
async def get_available_seats(
        ticket_id: int,
        session: AsyncSession = Depends(db_helper.scoped_session_dependency),
):
    """Получить список доступных мест для билета"""
    result = await crud.get_available_seats(session, ticket_id)
    if not result:
        raise HTTPException(status_code=404, detail="Нет доступных мест")
    return result


@router.post("/{ticket_id}/buy/", response_model=schemas.BuyTicketResponseSchema)
async def buy_tickets(
        ticket_id: int,
        buy_request: schemas.BuyTicketRequestSchema,
        request: Request,
        session: AsyncSession = Depends(db_helper.scoped_session_dependency),
):
    """
    Купить билеты

    - Если PAYMENT_ENABLED=True: создает платеж в YooKassa
    - Если PAYMENT_ENABLED=False: сразу покупает билеты
    """
    client_ip = request.client.host if request.client else "unknown"

    if settings.PAYMENT_ENABLED:
        # Режим с платежной системой
        ticket, seats = await crud.reserve_seats(
            session=session,
            ticket_id=ticket_id,
            seat_numbers=buy_request.seat_numbers
        )

        payment_data = await crud.create_payment_for_tickets(
            ticket=ticket,
            seats=seats,
            client_ip=client_ip
        )

        # Возвращаем данные для оплаты
        return {
            "payment_data": payment_data,
            "requires_payment": True,
            "message": "Требуется оплата через YooKassa"
        }
    else:
        # Режим без платежной системы - сразу покупаем
        result = await crud.buy_tickets_direct(
            session=session,
            ticket_id=ticket_id,
            seat_numbers=buy_request.seat_numbers,
            client_ip=client_ip
        )

        return {
            "requires_payment": False,
            "purchase": result,
            "message": "Билеты успешно приобретены (режим без оплаты)"
        }


from fastapi import BackgroundTasks  # Добавьте этот импорт

@router.post("/{ticket_id}/buy-direct/", response_model=schemas.BuyTicketResponseSchema)
async def buy_tickets_direct(
    ticket_id: int,
    buy_request: schemas.BuyTicketRequestSchema,
    request: Request,
    background_tasks: BackgroundTasks,  # Добавьте параметр
    session: AsyncSession = Depends(db_helper.scoped_session_dependency),
):
    """
    Купить билеты напрямую (без платежной системы)
    """
    client_ip = request.client.host if request.client else "unknown"

    result = await crud.buy_tickets_direct(
        session=session,
        ticket_id=ticket_id,
        seat_numbers=buy_request.seat_numbers,
        client_ip=client_ip,
        background_tasks=background_tasks  # Передаем background_tasks
    )

    return result


@router.post("/confirm-payment/{payment_id}/", response_model=schemas.BuyTicketResponseSchema)
async def confirm_payment(
        payment_id: str,
        request: Request,
        session: AsyncSession = Depends(db_helper.scoped_session_dependency),
):
    """
    Подтвердить покупку после оплаты
    """
    client_ip = request.client.host if request.client else "unknown"

    result = await crud.confirm_purchase(
        session=session,
        payment_id=payment_id,
        client_ip=client_ip
    )

    return result


@router.get("/check-payment/{payment_id}/")
async def check_payment_status(payment_id: str):
    """
    Проверить статус платежа
    """
    from payment_factory import payment_service

    status = await payment_service.check_payment_status(payment_id)
    return status


@router.get("/{ticket_id}/purchases/", response_model=List[schemas.BuyTicketResponseSchema])
async def get_purchase_history(
        ticket_id: int,
        session: AsyncSession = Depends(db_helper.scoped_session_dependency),
):
    """Получить историю покупок для билета"""
    result = await crud.get_purchase_history(session, ticket_id)
    return result


@router.get("/payment-status/")
async def get_payment_system_status():
    """Получить статус платежной системы"""
    return {
        "payment_enabled": settings.PAYMENT_ENABLED,
        "yookassa_test_mode": settings.YOOKASSA_TEST_MODE if settings.PAYMENT_ENABLED else None,
        "message": "Платежная система включена" if settings.PAYMENT_ENABLED else "Платежная система отключена (режим разработки)"
    }