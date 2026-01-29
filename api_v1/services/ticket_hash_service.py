import qrcode
from io import BytesIO
import base64
from datetime import datetime, timezone, timedelta
from typing import Dict, Any
import secrets
import jwt

from core.config import settings, auth_settings
from fastapi import HTTPException, status


class TicketHashService:
    """Сервис для генерации JWT токенов и QR-кодов для билетов"""

    def __init__(self):
        self.algorithm = auth_settings.ALGORITHM
        self.private_key = auth_settings.PRIVATE_KEY.read_text()
        self.public_key = auth_settings.PUBLIC_KEY.read_text()
        # Время жизни токена билета - 30 дней
        self.ticket_token_expiry = timedelta(days=30)

    def generate_ticket_token(self, buy_ticket_data: Dict[str, Any]) -> str:
        """
        Генерирует JWT токен для билета

        Args:
            buy_ticket_data: Данные покупки билета

        Returns:
            JWT токен билета
        """
        # Подготавливаем payload
        payload = {
            "sub": f"ticket_{buy_ticket_data['id']}",  # Subject
            "ticket_id": buy_ticket_data["ticket_id"],
            "buy_ticket_id": buy_ticket_data["id"],
            "seat_numbers": [seat.number for seat in buy_ticket_data.get("purchased_seats", [])],
            "seat_ids": [seat.id for seat in buy_ticket_data.get("purchased_seats", [])],
            "price": buy_ticket_data["price"],
            "buy_date": buy_ticket_data["buy_date"].isoformat(),
            "client_ip": buy_ticket_data["ip_address"],
            "event_name": buy_ticket_data["name"],
            "event_date": buy_ticket_data["date"].isoformat(),
            "event_start": buy_ticket_data["start"].isoformat(),
            "event_end": buy_ticket_data["end"].isoformat(),
            "iat": datetime.now(timezone.utc),
            "jti": secrets.token_hex(16),
            "type": "ticket_access"  # Тип токена
        }

        # Устанавливаем время истечения
        expire = datetime.now(timezone.utc) + self.ticket_token_expiry
        payload.update({"exp": expire})

        # Генерируем JWT
        token = jwt.encode(
            payload,
            self.private_key,
            algorithm=self.algorithm
        )

        return token

    def generate_qr_code(self, ticket_token: str, ticket_id: int = None) -> str:
        """
        Генерирует QR-код с JWT токеном билета

        Args:
            ticket_token: JWT токен билета
            ticket_id: ID билета (опционально)

        Returns:
            Base64 строка с изображением QR-кода
        """
        # Создаем данные для QR-кода
        qr_data = f"TICKET:{ticket_token}"
        if ticket_id:
            qr_data = f"TICKET:{ticket_id}:{ticket_token}"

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

    def verify_ticket_token(self, ticket_token: str) -> Dict[str, Any]:
        """
        Проверяет валидность JWT токена билета

        Args:
            ticket_token: JWT токен для проверки

        Returns:
            Dict: Данные из токена, если он валиден

        Raises:
            HTTPException: Если токен невалиден
        """
        try:
            # Декодируем и проверяем JWT
            payload = jwt.decode(
                ticket_token,
                self.public_key,
                algorithms=[self.algorithm]
            )

            # Проверяем тип токена
            if payload.get("type") != "ticket_access":
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid token type"
                )

            return payload

        except jwt.ExpiredSignatureError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Ticket token has expired"
            )
        except jwt.InvalidTokenError as e:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Invalid ticket token: {str(e)}"
            )

    def extract_ticket_data(self, ticket_token: str) -> Dict[str, Any]:
        """
        Извлекает данные из JWT токена без проверки подписи
        (Только для чтения данных, не для авторизации!)
        """
        try:
            payload = jwt.decode(
                ticket_token,
                self.public_key,
                algorithms=[self.algorithm],
                options={"verify_signature": False}
            )

            return payload
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Failed to extract ticket data: {str(e)}"
            )


# Глобальный экземпляр
ticket_hash_service = TicketHashService()