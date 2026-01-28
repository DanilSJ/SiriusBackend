import hashlib
import hmac
import qrcode
from io import BytesIO
import base64
from datetime import datetime
from typing import Dict, Any
import secrets
import os

from core.config import settings


class TicketHashService:
    """Сервис для генерации защищенных хешей и QR-кодов для билетов"""

    def __init__(self):
        # Секретный ключ для подписи хешей
        self.secret_key = settings.YANDEX_SECRET_KEY

    def generate_ticket_hash(self, ticket_data: Dict[str, Any]) -> str:
        """
        Генерирует защищенный хеш для билета

        Args:
            ticket_data: Данные билета

        Returns:
            Уникальный хеш билета
        """
        # Создаем строку для хеширования
        data_to_hash = f"""
        {ticket_data.get('ticket_id')}
        {ticket_data.get('buy_ticket_id')}
        {ticket_data.get('seat_numbers')}
        {ticket_data.get('price')}
        {ticket_data.get('buy_date')}
        {ticket_data.get('client_ip')}
        {datetime.now().timestamp()}
        {secrets.token_hex(8)}
        """

        # Генерируем HMAC-SHA256
        hash_obj = hmac.new(
            self.secret_key.encode(),
            data_to_hash.encode(),
            hashlib.sha256
        )

        # Возвращаем hex строку
        return hash_obj.hexdigest()

    def generate_qr_code(self, ticket_hash: str, ticket_id: int) -> str:
        """
        Генерирует QR-код с хешем билета

        Args:
            ticket_hash: Хеш билета
            ticket_id: ID билета

        Returns:
            Base64 строка с изображением QR-кода
        """
        # Создаем данные для QR-кода
        qr_data = f"TICKET:{ticket_id}:{ticket_hash}"

        # Генерируем QR-код
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(qr_data)
        qr.make(fit=True)

        # Создаем изображение
        img = qr.make_image(fill_color="black", back_color="white")

        # Конвертируем в base64
        buffered = BytesIO()
        img.save(buffered, format="PNG")
        img_str = base64.b64encode(buffered.getvalue()).decode()

        return f"data:image/png;base64,{img_str}"

    def verify_ticket_hash(self, ticket_hash: str, ticket_data: Dict[str, Any]) -> bool:
        """
        Проверяет валидность хеша билета

        Args:
            ticket_hash: Хеш для проверки
            ticket_data: Исходные данные билета

        Returns:
            bool: Валиден ли хеш
        """
        # Генерируем хеш заново для проверки
        expected_hash = self.generate_ticket_hash(ticket_data)

        # Сравниваем хеши
        return hmac.compare_digest(ticket_hash, expected_hash)


# Глобальный экземпляр
ticket_hash_service = TicketHashService()