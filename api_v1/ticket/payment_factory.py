from typing import Optional, Dict, Any
from datetime import datetime
import uuid
from core.config import settings


class MockPaymentService:
    """Mock сервис для работы без реальной платежной системы"""

    async def create_payment(
            self,
            amount: float,
            description: str,
            metadata: Dict[str, str],
            return_url: str = None
    ) -> Dict[str, Any]:
        """Создать mock платеж"""
        payment_id = f"mock_{uuid.uuid4().hex[:8]}"

        return {
            "id": payment_id,
            "status": "succeeded",  # Сразу успешный в mock режиме
            "paid": True,
            "amount": {
                "value": str(amount),
                "currency": "RUB"
            },
            "confirmation": {
                "type": "redirect",
                "confirmation_url": f"{settings.BASE_URL}/mock-payment-success/{payment_id}",
                "return_url": return_url or f"{settings.BASE_URL}/payment/success"
            },
            "created_at": datetime.now().isoformat(),
            "description": description,
            "metadata": metadata
        }

    async def check_payment_status(self, payment_id: str) -> Dict[str, Any]:
        """Проверить статус mock платежа"""
        return {
            "payment_id": payment_id,
            "status": "succeeded",
            "paid": True,
            "amount": {
                "value": "0.00",
                "currency": "RUB"
            },
            "metadata": {},
            "created_at": datetime.now().isoformat()
        }


class YooKassaPaymentService:
    """Реальный сервис YooKassa"""

    def __init__(self):
        import yookassa
        from yookassa import Payment

        yookassa.Configuration.configure(
            account_id=settings.YOOKASSA_SHOP_ID,
            secret_key=settings.YOOKASSA_SECRET_KEY
        )
        self.Payment = Payment

    async def create_payment(
            self,
            amount: float,
            description: str,
            metadata: Dict[str, str],
            return_url: str = None
    ) -> Dict[str, Any]:
        """Создать реальный платеж в YooKassa"""
        if return_url is None:
            return_url = settings.YOOKASSA_RETURN_URL

        idempotence_key = str(uuid.uuid4())

        payment = self.Payment.create({
            "amount": {
                "value": f"{amount:.2f}",
                "currency": "RUB"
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
            "paid": payment.paid,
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
        """Проверить статус платежа в YooKassa"""
        import yookassa
        from yookassa import Payment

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


def get_payment_service():
    """Фабрика для получения платежного сервиса"""
    if settings.PAYMENT_ENABLED:
        try:
            return YooKassaPaymentService()
        except Exception as e:
            print(f"⚠️ Не удалось инициализировать YooKassa, используем mock: {e}")
            return MockPaymentService()
    else:
        print("ℹ️ Платежная система отключена, используем mock сервис")
        return MockPaymentService()


# Глобальный экземпляр
payment_service = get_payment_service()