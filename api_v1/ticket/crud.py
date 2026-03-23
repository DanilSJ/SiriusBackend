from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from datetime import datetime
from typing import List, Tuple, Dict, Any

from starlette import status

from core.models import Ticket, Seat, BuyTicket
from . import schemas
from .payment_factory import payment_service
from core.config import settings
from sqlalchemy.orm import selectinload
from api_v1.services.email_service import email_service
from fastapi import BackgroundTasks

from ..services.ticket_hash_service import ticket_hash_service


async def get_tickets(session: AsyncSession) -> list[Ticket]:
    stmt = select(Ticket).order_by(Ticket.id)
    result = await session.execute(stmt)
    tickets = result.scalars().all()
    return list(tickets)

async def create_ticket_with_seats(
        session: AsyncSession,
        ticket_data: schemas.TicketCreateSchema
) -> Ticket:
    """
    Создать билет с указанным количеством мест
    """
    try:
        # Создаем билет
        ticket = Ticket(
            name=ticket_data.name,
            start=ticket_data.start,
            end=ticket_data.end,
            date=ticket_data.date,
            seats=ticket_data.seats,
            price=ticket_data.price
        )

        session.add(ticket)
        await session.flush()  # Получаем ID билета

        # Создаем места
        seats_to_create = []
        for seat_number in range(1, ticket_data.seats + 1):
            seat = Seat(
                number=seat_number,
                purchased=False,
                ticket_id=ticket.id
            )
            seats_to_create.append(seat)

        session.add_all(seats_to_create)
        await session.commit()

        # Обновляем объект билета, чтобы включить созданные места
        await session.refresh(ticket, attribute_names=['seat_objects'])

        # Возвращаем данные с количеством созданных мест
        return {
            "id": ticket.id,
            "name": ticket.name,
            "start": ticket.start,
            "end": ticket.end,
            "date": ticket.date,
            "seats": ticket.seats,
            "price": ticket.price,
            "created_seats": len(seats_to_create)
        }

    except SQLAlchemyError as e:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Ошибка базы данных при создании билета: {str(e)}"
        )
    except Exception as e:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Ошибка при создании билета: {str(e)}"
        )


async def get_ticket(session: AsyncSession, ticket_id: int) -> Ticket | None:
    return await session.get(Ticket, ticket_id)


async def get_ticket_with_seats(session: AsyncSession, ticket_id: int) -> Ticket | None:
    """Получить билет с загруженными местами"""
    stmt = (
        select(Ticket)
        .where(Ticket.id == ticket_id)
        .options(selectinload(Ticket.seat_objects))
    )
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def get_available_seats(session: AsyncSession, ticket_id: int) -> List[Seat]:
    """Получить доступные места для указанного билета"""
    stmt = select(Seat).where(
        and_(
            Seat.ticket_id == ticket_id,
            Seat.purchased == False
        )
    ).order_by(Seat.number)

    result = await session.execute(stmt)
    return list(result.scalars().all())


async def get_seats_by_numbers(session: AsyncSession, ticket_id: int, seat_numbers: List[int]) -> List[Seat]:
    """Получить места по номерам для указанного билета"""
    stmt = select(Seat).where(
        and_(
            Seat.ticket_id == ticket_id,
            Seat.number.in_(seat_numbers)
        )
    )

    result = await session.execute(stmt)
    return list(result.scalars().all())


async def reserve_seats(
        session: AsyncSession,
        ticket_id: int,
        seat_numbers: List[int]
) -> Tuple[Ticket, List[Seat]]:
    """
    Резервирование мест
    """
    try:
        ticket = await get_ticket(session, ticket_id)
        if not ticket:
            raise HTTPException(status_code=404, detail="Билет не найден")

        seats = await get_seats_by_numbers(session, ticket_id, seat_numbers)

        if len(seats) != len(seat_numbers):
            existing_numbers = {seat.number for seat in seats}
            missing_numbers = [num for num in seat_numbers if num not in existing_numbers]
            raise HTTPException(
                status_code=400,
                detail=f"Места {missing_numbers} не существуют"
            )

        purchased_seats = [seat for seat in seats if seat.purchased]
        if purchased_seats:
            purchased_numbers = [seat.number for seat in purchased_seats]
            raise HTTPException(
                status_code=400,
                detail=f"Места {purchased_numbers} уже куплены"
            )

        if len(seat_numbers) > ticket.seats:
            raise HTTPException(
                status_code=400,
                detail=f"Доступно только {ticket.seats} мест"
            )

        return ticket, seats

    except SQLAlchemyError as e:
        raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")


async def create_payment_for_tickets(
        ticket: Ticket,
        seats: List[Seat],
        client_ip: str
) -> Dict[str, Any]:
    """
    Создать платеж (реальный или mock)
    """
    try:
        total_amount = ticket.price * len(seats)
        seat_numbers = [seat.number for seat in seats]

        description = f"Покупка {len(seats)} билетов на {ticket.name}"

        metadata = {
            "ticket_id": str(ticket.id),
            "ticket_name": ticket.name,
            "seat_numbers": ",".join(map(str, seat_numbers)),
            "total_seats": str(len(seats)),
            "price_per_ticket": str(ticket.price),
            "total_amount": str(total_amount),
            "client_ip": client_ip,
            "action": "ticket_purchase",
            "reservation_time": datetime.now().isoformat(),
            "payment_enabled": str(settings.PAYMENT_ENABLED)
        }

        # Создаем платеж через фабрику
        payment_data = await payment_service.create_payment(
            amount=total_amount,
            description=description,
            metadata=metadata
        )

        return payment_data

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Ошибка при создании платежа: {str(e)}"
        )


async def get_buy_ticket_with_seats(
        session: AsyncSession,
        buy_ticket_id: int
) -> BuyTicket:
    """Получить покупку с загруженными местами"""
    stmt = (
        select(BuyTicket)
        .where(BuyTicket.id == buy_ticket_id)
        .options(selectinload(BuyTicket.purchased_seats))
    )
    result = await session.execute(stmt)
    return result.scalar_one()


async def confirm_purchase(
        session: AsyncSession,
        payment_id: str,
        client_ip: str
) -> BuyTicket:
    """
    Подтвердить покупку после оплаты
    """
    try:
        # Проверяем статус платежа
        payment_status = await payment_service.check_payment_status(payment_id)

        # Если платежная система отключена, имитируем успешную оплату
        if not settings.PAYMENT_ENABLED:
            payment_status["paid"] = True
            payment_status["status"] = "succeeded"

        if not payment_status.get("paid", False):
            raise HTTPException(
                status_code=400,
                detail="Платеж не оплачен"
            )

        metadata = payment_status.get("metadata", {})
        ticket_id = int(metadata.get("ticket_id", 0))

        seat_numbers_str = metadata.get("seat_numbers", "")
        seat_numbers = [int(num.strip()) for num in seat_numbers_str.split(",") if num.strip()]

        if not ticket_id or not seat_numbers:
            raise HTTPException(
                status_code=400,
                detail="Неверные данные в платеже"
            )

        ticket = await get_ticket(session, ticket_id)
        if not ticket:
            raise HTTPException(status_code=404, detail="Билет не найден")

        seats = await get_seats_by_numbers(session, ticket_id, seat_numbers)

        # Создаем запись о покупке
        buy_ticket = BuyTicket(
            name=ticket.name,
            start=ticket.start,
            end=ticket.end,
            date=ticket.date,
            price=int(payment_status["amount"]["value"]),
            buy_date=datetime.now(),
            ip_address=client_ip,
            ticket_id=ticket_id
        )

        session.add(buy_ticket)
        await session.flush()

        # Обновляем места как купленные
        for seat in seats:
            seat.purchased = True
            seat.buy_ticket_id = buy_ticket.id

        # Обновляем количество доступных мест
        ticket.seats = ticket.seats - len(seats)

        await session.commit()
        await session.refresh(buy_ticket)

        return await get_buy_ticket_with_seats(session, buy_ticket.id)

    except HTTPException:
        await session.rollback()
        raise
    except SQLAlchemyError as e:
        await session.rollback()
        raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")
    except Exception as e:
        await session.rollback()
        raise HTTPException(status_code=500, detail=f"Ошибка при подтверждении покупки: {str(e)}")


async def buy_tickets_direct(
        session: AsyncSession,
        ticket_id: int,
        seat_numbers: List[int],
        client_ip: str,
        background_tasks: BackgroundTasks = None
) -> BuyTicket:
    """
    Прямая покупка билетов
    """
    try:
        ticket, seats = await reserve_seats(session, ticket_id, seat_numbers)

        buy_ticket = BuyTicket(
            name=ticket.name,
            start=ticket.start,
            end=ticket.end,
            date=ticket.date,
            price=ticket.price * len(seats),
            buy_date=datetime.now(),
            ip_address=client_ip,
            ticket_id=ticket_id
        )

        session.add(buy_ticket)
        await session.flush()

        # Обновляем места
        for seat in seats:
            seat.purchased = True
            seat.buy_ticket_id = buy_ticket.id

        # Обновляем билет
        ticket.seats = ticket.seats - len(seats)

        # КОММИТ перед загрузкой отношений
        await session.commit()

        # ЯВНО ЗАГРУЖАЕМ данные с отношениями
        stmt = (
            select(BuyTicket)
            .where(BuyTicket.id == buy_ticket.id)
            .options(selectinload(BuyTicket.purchased_seats))
        )
        result = await session.execute(stmt)
        buy_ticket = result.scalar_one()

        # ГЕНЕРИРУЕМ JWT ТОКЕН ДЛЯ БИЛЕТА
        ticket_data_for_token = {
            "id": buy_ticket.id,
            "name": buy_ticket.name,
            "start": buy_ticket.start,
            "end": buy_ticket.end,
            "date": buy_ticket.date,
            "price": buy_ticket.price,
            "buy_date": buy_ticket.buy_date,
            "ip_address": buy_ticket.ip_address,
            "ticket_id": buy_ticket.ticket_id
        }

        ticket_token = ticket_hash_service.generate_ticket_token(ticket_data_for_token)

        # ОБНОВЛЯЕМ ТОКЕН В БАЗЕ (новая транзакция)
        buy_ticket.ticket_token = ticket_token
        await session.commit()

        # Отправляем email в фоновом режиме
        if background_tasks:
            background_tasks.add_task(
                email_service.send_ticket_confirmation,
                buy_ticket_data={
                    "id": buy_ticket.id,
                    "name": buy_ticket.name,
                    "start": buy_ticket.start,
                    "end": buy_ticket.end,
                    "date": buy_ticket.date,
                    "price": buy_ticket.price,
                    "buy_date": buy_ticket.buy_date,
                    "ip_address": buy_ticket.ip_address,
                    "ticket_id": buy_ticket.ticket_id,
                    "ticket_token": ticket_token
                },
                purchased_seats=buy_ticket.purchased_seats  # Теперь будет содержать данные
            )

        return buy_ticket

    except SQLAlchemyError as e:
        await session.rollback()
        raise HTTPException(status_code=500, detail=f"Ошибка базы данных: {str(e)}")
    except Exception as e:
        await session.rollback()
        raise HTTPException(status_code=500, detail=f"Ошибка при покупке: {str(e)}")

async def get_purchase_history(session: AsyncSession, ticket_id: int) -> List[BuyTicket]:
    """Получить историю покупок для билета"""
    stmt = (
        select(BuyTicket)
        .where(BuyTicket.ticket_id == ticket_id)
        .order_by(BuyTicket.buy_date.desc())
        .options(selectinload(BuyTicket.purchased_seats))
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())
