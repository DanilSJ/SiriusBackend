from fastapi import APIRouter, Depends, HTTPException, Request, status, BackgroundTasks
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List

from sqlalchemy.orm import selectinload

from core.models import db_helper, BuyTicket
from core.config import settings
from . import schemas
from . import crud
from api_v1.services.ticket_hash_service import ticket_hash_service
from api_v1.auth.views import get_token, get_current_user


router = APIRouter()

@router.get("/", response_model=list[schemas.TicketSchema])
async def get_tickets(
    session: AsyncSession = Depends(db_helper.scoped_session_dependency),
):
    return await crud.get_tickets(session)


@router.post("/create/",
             response_model=schemas.TicketSchema,
             status_code=status.HTTP_201_CREATED)
async def create_ticket(
        ticket_data: schemas.TicketCreateSchema,
        token: str = Depends(get_token),
        session: AsyncSession = Depends(db_helper.scoped_session_dependency),
):
    """
    Создать новый билет с указанным количеством мест

    - Автоматически создает указанное количество мест в таблице Seat
    - Каждое место получает уникальный номер от 1 до N
    - Все места изначально имеют статус "не куплено"
    """
    user_id = await get_current_user(token)
    if not user_id:
        raise HTTPException(
            status_code=401,
            detail="Incorrect username or password",
        )


    return await crud.create_ticket_with_seats(session, ticket_data)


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


@router.post("/{ticket_id}/buy/", response_model=schemas.DirectPurchaseResponseSchema)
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
            "purchase": None,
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

        # Используем model_validate вместо model_dump
        purchase_schema = schemas.BuyTicketResponseSchema.model_validate(result)

        return {
            "requires_payment": False,
            "purchase": purchase_schema,
            "payment_data": None,
            "message": "Билеты успешно приобретены (режим без оплаты)"
        }


@router.post("/{ticket_id}/buy-direct/", response_model=schemas.DirectPurchaseResponseSchema)
async def buy_tickets_direct(
        ticket_id: int,
        buy_request: schemas.BuyTicketRequestSchema,
        request: Request,
        background_tasks: BackgroundTasks,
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
        background_tasks=background_tasks
    )

    # Используем model_validate
    purchase_schema = schemas.BuyTicketResponseSchema.model_validate(result)

    return {
        "requires_payment": False,
        "purchase": purchase_schema,
        "payment_data": None,
        "message": "Билеты успешно приобретены"
    }

from fastapi import BackgroundTasks


@router.post("/{ticket_id}/buy-direct/", response_model=schemas.BuyTicketResponseSchema)
async def buy_tickets_direct(
        ticket_id: int,
        buy_request: schemas.BuyTicketRequestSchema,
        request: Request,
        background_tasks: BackgroundTasks,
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
        background_tasks=background_tasks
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


@router.get("/verify-ticket/{ticket_token}")
async def verify_ticket_token(
        ticket_token: str,
        session: AsyncSession = Depends(db_helper.scoped_session_dependency),
):
    """
    Проверить валидность токена билета
    """
    try:
        # Проверяем токен
        payload = ticket_hash_service.verify_ticket_token(ticket_token)

        # Проверяем существование покупки в базе
        stmt = select(BuyTicket).where(BuyTicket.ticket_token == ticket_token)
        result = await session.execute(stmt)
        buy_ticket = result.scalar_one_or_none()

        if not buy_ticket:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Билет не найден в базе данных"
            )

        return {
            "valid": True,
            "ticket_data": payload,
            "buy_ticket_id": buy_ticket.id,
            "event_name": buy_ticket.name,
            "event_date": buy_ticket.date,
            "event_time": buy_ticket.start,
            "message": "Билет действителен"
        }

    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Ошибка при проверке токена: {str(e)}"
        )


@router.get("/ticket/{ticket_token}/details")
async def get_ticket_details_by_token(
        ticket_token: str,
        session: AsyncSession = Depends(db_helper.scoped_session_dependency),
):
    """
    Получить детали билета по токену
    """
    stmt = (
        select(BuyTicket)
        .where(BuyTicket.ticket_token == ticket_token)
        .options(selectinload(BuyTicket.purchased_seats))
    )
    result = await session.execute(stmt)
    buy_ticket = result.scalar_one_or_none()

    if not buy_ticket:
        raise HTTPException(status_code=404, detail="Билет не найден")

    return buy_ticket