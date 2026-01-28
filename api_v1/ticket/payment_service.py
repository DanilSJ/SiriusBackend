import uuid
from datetime import datetime
from typing import Dict, Any
import yookassa
from yookassa import Payment

from core.config import settings


class PaymentService:
    def __init__(self):
        # Конфигурация YooKassa
        yookassa.Configuration.configure(
            account_id=settings.YOOKASSA_SHOP_ID,
            secret_key=settings.YOOKASSA_SECRET_KEY
        )

    async def create_payment(
            self,
            amount: float,
            description: str,
            metadata: Dict[str, Any],
            return_url: str = None
    ) -> Dict[str, Any]:
        """
        Создать платеж в YooKassa

        Args:
            amount: Сумма платежа в рублях
            description: Описание платежа
            metadata: Дополнительные данные
            return_url: URL для возврата после оплаты

        Returns:
            Словарь с данными платежа
        """
        if return_url is None:
            return_url = settings.YOOKASSA_RETURN_URL

        # Создаем уникальный idempotence_key
        idempotence_key = str(uuid.uuid4())

        # Создаем платеж
        payment = Payment.create({
            "amount": {
                "value": str(amount),
                "currency": "RUB"
            },
            "payment_method_data": {
                "type": "bank_card"
            },
            "confirmation": {
                "type": "redirect",
                "return_url": return_url
            },
            "capture": True,
            "description": description,
            "metadata": metadata,
            "test": settings.YOOKASSA_TEST_MODE
        }, idempotence_key)

        return {
            "id": payment.id,
            "status": payment.status,
            "amount": {
                "value": payment.amount.value,
                "currency": payment.amount.currency
            },
            "confirmation": {
                "type": payment.confirmation.type,
                "confirmation_url": payment.confirmation.confirmation_url
            },
            "created_at": payment.created_at,
            "description": payment.description,
            "metadata": payment.metadata
        }

    async def check_payment_status(self, payment_id: str) -> Dict[str, Any]:
        """
        Проверить статус платежа

        Args:
            payment_id: ID платежа в YooKassa

        Returns:
            Словарь со статусом платежа
        """
        payment = Payment.find_one(payment_id)

        return {
            "payment_id": payment.id,
            "status": payment.status,
            "paid": payment.paid,
            "amount": {
                "value": payment.amount.value,
                "currency": payment.amount.currency
            },
            "metadata": payment.metadata,
            "created_at": payment.created_at
        }

    async def cancel_payment(self, payment_id: str) -> Dict[str, Any]:
        """
        Отменить платеж

        Args:
            payment_id: ID платежа в YooKassa

        Returns:
            Словарь с результатом отмены
        """
        idempotence_key = str(uuid.uuid4())
        payment = Payment.cancel(payment_id, idempotence_key)

        return {
            "payment_id": payment.id,
            "status": payment.status,
            "cancelled": True
        }


# Создаем глобальный экземпляр сервиса
payment = PaymentService()