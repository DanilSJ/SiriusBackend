from datetime import datetime

import aiosmtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.image import MIMEImage
import os
from typing import Dict, Any
import logging

from core.config import settings
from .ticket_hash_service import ticket_hash_service

logger = logging.getLogger(__name__)


class EmailService:
    def __init__(self):
        self.username = settings.YANDEX_USERNAME
        self.password = settings.YANDEX_PASSWORD
        self.host = "smtp.yandex.ru"
        self.port = 465
        self.use_ssl = True

    async def send_email(
            self,
            to_email: str,
            subject: str,
            text_content: str,
            html_content: str
    ) -> bool:
        """Отправить email через Яндекс"""
        if not self.username or not self.password:
            logger.error("Не указаны учетные данные Яндекс")
            return False

        try:
            # Создаем сообщение
            message = MIMEMultipart("related")
            message["From"] = self.username
            message["To"] = to_email
            message["Subject"] = subject

            # Создаем альтернативные части
            alt = MIMEMultipart("alternative")
            message.attach(alt)

            # Текстовая часть
            text_part = MIMEText(text_content, "plain", "utf-8")
            alt.attach(text_part)

            # HTML часть
            html_part = MIMEText(html_content, "html", "utf-8")
            alt.attach(html_part)

            # Отправляем
            smtp = aiosmtplib.SMTP(
                hostname=self.host,
                port=self.port,
                use_tls=self.use_ssl
            )

            await smtp.connect()
            await smtp.login(self.username, self.password)
            await smtp.send_message(message)
            await smtp.quit()

            logger.info(f"Email отправлен на {to_email}")
            return True

        except Exception as e:
            logger.error(f"Ошибка отправки email: {e}")
            return False

    async def send_ticket_confirmation(
            self,
            buy_ticket_data: Dict[str, Any],
            purchased_seats: list
    ) -> bool:
        """Отправить подтверждение покупки билета с QR-кодом"""

        # Используем уже существующий токен из данных покупки
        ticket_token = buy_ticket_data.get("ticket_token")

        if not ticket_token:
            # Если токен не передан, генерируем новый
            ticket_data_for_token = {
                "id": buy_ticket_data["id"],
                "name": buy_ticket_data["name"],
                "start": buy_ticket_data["start"],
                "end": buy_ticket_data["end"],
                "date": buy_ticket_data["date"],
                "price": buy_ticket_data["price"],
                "buy_date": buy_ticket_data["buy_date"],
                "ip_address": buy_ticket_data["ip_address"],
                "ticket_id": buy_ticket_data["ticket_id"],
                "purchased_seats": purchased_seats
            }
            ticket_token = ticket_hash_service.generate_ticket_token(ticket_data_for_token)

        # Генерируем QR-код с токеном
        qr_code_base64 = ticket_hash_service.generate_qr_code(
            ticket_token,
            buy_ticket_data["id"]
        )

        # Форматируем дату
        event_date = buy_ticket_data["date"].strftime("%d.%m.%Y")
        event_time = buy_ticket_data["start"].strftime("%H:%M")
        buy_date = buy_ticket_data["buy_date"].strftime("%d.%m.%Y %H:%M")

        # Создаем HTML содержимое
        html_content = self._create_ticket_html(
            ticket_data=buy_ticket_data,
            purchased_seats=purchased_seats,
            ticket_token=ticket_token,  # Изменяем на ticket_token
            qr_code_base64=qr_code_base64,
            event_date=event_date,
            event_time=event_time,
            buy_date=buy_date
        )

        # Текстовое содержимое (обновляем)
        text_content = f"""
        ЭЛЕКТРОННЫЙ БИЛЕТ

        Событие: {buy_ticket_data['name']}
        Дата: {event_date} в {event_time}
        Места: {', '.join(str(seat.number) for seat in purchased_seats)}

        Токен билета: {ticket_token}
        Номер покупки: {buy_ticket_data['id']}

        Сохраните этот email. Для входа покажите QR-код или номер билета.

        С уважением,
        Система продажи билетов
        """

        subject = f"✅ Ваш билет на {buy_ticket_data['name']}"

        return await self.send_email(
            to_email="danilchagarnoy@yandex.ru",  # Ваш email
            subject=subject,
            text_content=text_content,
            html_content=html_content
        )

    def _create_ticket_html(
            self,
            ticket_data: Dict[str, Any],
            purchased_seats: list,
            ticket_token: str,  # Изменяем на ticket_token
            qr_code_base64: str,
            event_date: str,
            event_time: str,
            buy_date: str
    ) -> str:
        """Создать HTML содержимое билета"""

        seats_html = "".join([
            f'<div class="seat">{seat.number}</div>'
            for seat in purchased_seats
        ])

        return f"""
        <!DOCTYPE html>
        <html lang="ru">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Ваш билет</title>
            <style>
                * {{
                    margin: 0;
                    padding: 0;
                    box-sizing: border-box;
                    font-family: 'Arial', sans-serif;
                }}

                body {{
                    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                    min-height: 100vh;
                    display: flex;
                    justify-content: center;
                    align-items: center;
                    padding: 20px;
                }}

                .ticket-container {{
                    max-width: 800px;
                    width: 100%;
                }}

                .ticket {{
                    background: white;
                    border-radius: 25px;
                    overflow: hidden;
                    box-shadow: 0 20px 60px rgba(0,0,0,0.3);
                    position: relative;
                }}

                .ticket-header {{
                    background: linear-gradient(135deg, #ff6b6b 0%, #ee5a52 100%);
                    color: white;
                    padding: 30px;
                    text-align: center;
                }}

                .ticket-header h1 {{
                    font-size: 28px;
                    margin-bottom: 10px;
                    font-weight: bold;
                }}

                .ticket-header .subtitle {{
                    font-size: 16px;
                    opacity: 0.9;
                }}

                .ticket-content {{
                    padding: 40px;
                    display: grid;
                    grid-template-columns: 1fr 1fr;
                    gap: 30px;
                }}

                .ticket-info {{
                    display: flex;
                    flex-direction: column;
                    gap: 25px;
                }}

                .info-section {{
                    background: #f8f9fa;
                    padding: 20px;
                    border-radius: 15px;
                    border-left: 5px solid #4CAF50;
                }}

                .info-section h3 {{
                    color: #333;
                    margin-bottom: 15px;
                    font-size: 18px;
                    display: flex;
                    align-items: center;
                    gap: 10px;
                }}

                .info-section h3 i {{
                    color: #4CAF50;
                }}

                .info-row {{
                    display: flex;
                    justify-content: space-between;
                    margin-bottom: 12px;
                    padding-bottom: 12px;
                    border-bottom: 1px solid #e9ecef;
                }}

                .info-label {{
                    color: #666;
                    font-weight: 500;
                }}

                .info-value {{
                    color: #333;
                    font-weight: bold;
                }}

                .seats-container {{
                    display: flex;
                    flex-wrap: wrap;
                    gap: 10px;
                    margin-top: 15px;
                }}

                .seat {{
                    background: linear-gradient(135deg, #4CAF50 0%, #45a049 100%);
                    color: white;
                    padding: 10px 18px;
                    border-radius: 25px;
                    font-weight: bold;
                    font-size: 16px;
                    box-shadow: 0 4px 6px rgba(76, 175, 80, 0.3);
                }}

                .qr-section {{
                    display: flex;
                    flex-direction: column;
                    align-items: center;
                    justify-content: center;
                    text-align: center;
                }}

                .qr-code {{
                    width: 250px;
                    height: 250px;
                    background: white;
                    border: 2px dashed #ddd;
                    border-radius: 15px;
                    padding: 15px;
                    margin-bottom: 20px;
                }}

                .qr-code img {{
                    width: 100%;
                    height: 100%;
                    object-fit: contain;
                }}

                .ticket-hash {{
                    background: #f1f3f4;
                    padding: 15px;
                    border-radius: 10px;
                    font-family: monospace;
                    font-size: 12px;
                    word-break: break-all;
                    margin-top: 20px;
                    color: #555;
                }}

                .ticket-footer {{
                    background: #f8f9fa;
                    padding: 25px 40px;
                    border-top: 2px dashed #ddd;
                    text-align: center;
                    color: #666;
                    font-size: 14px;
                }}

                .ticket-id {{
                    background: linear-gradient(135deg, #2196F3 0%, #21CBF3 100%);
                    color: white;
                    padding: 10px 25px;
                    border-radius: 25px;
                    font-size: 18px;
                    font-weight: bold;
                    display: inline-block;
                    margin-bottom: 15px;
                }}

                .instructions {{
                    background: #e3f2fd;
                    padding: 20px;
                    border-radius: 15px;
                    margin-top: 20px;
                    text-align: left;
                }}

                .instructions h4 {{
                    color: #1976d2;
                    margin-bottom: 10px;
                }}

                .instructions ul {{
                    padding-left: 20px;
                    color: #555;
                }}

                .instructions li {{
                    margin-bottom: 8px;
                }}

                @media (max-width: 768px) {{
                    .ticket-content {{
                        grid-template-columns: 1fr;
                    }}

                    .ticket {{
                        border-radius: 15px;
                    }}

                    .ticket-header {{
                        padding: 20px;
                    }}

                    .ticket-header h1 {{
                        font-size: 22px;
                    }}
                }}

                /* Анимация */
                @keyframes fadeIn {{
                    from {{ opacity: 0; transform: translateY(20px); }}
                    to {{ opacity: 1; transform: translateY(0); }}
                }}

                .ticket {{
                    animation: fadeIn 0.6s ease-out;
                }}

                /* Декоративные элементы */
                .corner-decoration {{
                    position: absolute;
                    width: 60px;
                    height: 60px;
                    background: #ff6b6b;
                    border-radius: 50%;
                    opacity: 0.1;
                }}

                .corner-1 {{ top: -30px; left: -30px; }}
                .corner-2 {{ top: -30px; right: -30px; }}
                .corner-3 {{ bottom: -30px; left: -30px; }}
                .corner-4 {{ bottom: -30px; right: -30px; }}
            </style>
            <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
        </head>
        <body>
            <div class="ticket-container">
                <div class="ticket">
                    <!-- Декоративные углы -->
                    <div class="corner-decoration corner-1"></div>
                    <div class="corner-decoration corner-2"></div>
                    <div class="corner-decoration corner-3"></div>
                    <div class="corner-decoration corner-4"></div>

                    <div class="ticket-header">
                        <h1><i class="fas fa-ticket-alt"></i> ЭЛЕКТРОННЫЙ БИЛЕТ</h1>
                        <div class="subtitle">Сохраните этот email для входа на мероприятие</div>
                    </div>

                    <div class="ticket-content">
                        <div class="ticket-info">
                            <div class="info-section">
                                <h3><i class="fas fa-calendar-alt"></i> Информация о событии</h3>
                                <div class="info-row">
                                    <span class="info-label">Событие:</span>
                                    <span class="info-value">{ticket_data['name']}</span>
                                </div>
                                <div class="info-row">
                                    <span class="info-label">Дата:</span>
                                    <span class="info-value">{event_date}</span>
                                </div>
                                <div class="info-row">
                                    <span class="info-label">Время:</span>
                                    <span class="info-value">{event_time}</span>
                                </div>
                                <div class="info-row">
                                    <span class="info-label">Продолжительность:</span>
                                    <span class="info-value">3 часа</span>
                                </div>
                            </div>

                            <div class="info-section">
                                <h3><i class="fas fa-chair"></i> Ваши места</h3>
                                <div class="info-row">
                                    <span class="info-label">Количество мест:</span>
                                    <span class="info-value">{len(purchased_seats)}</span>
                                </div>
                                <div class="info-row">
                                    <span class="info-label">Общая стоимость:</span>
                                    <span class="info-value">{ticket_data['price']} ₽</span>
                                </div>
                                <div class="seats-container">
                                    {seats_html}
                                </div>
                            </div>

                            <div class="info-section">
                                <h3><i class="fas fa-receipt"></i> Информация о покупке</h3>
                                <div class="info-row">
                                    <span class="info-label">Номер покупки:</span>
                                    <span class="info-value">#{ticket_data['id']}</span>
                                </div>
                                <div class="info-row">
                                    <span class="info-label">Дата покупки:</span>
                                    <span class="info-value">{buy_date}</span>
                                </div>
                                <div class="info-row">
                                    <span class="info-label">Способ оплаты:</span>
                                    <span class="info-value">Онлайн оплата</span>
                                </div>
                            </div>
                        </div>

                        <div class="qr-section">
                            <div class="ticket-id">БИЛЕТ №{ticket_data['id']}</div>

                            <div class="qr-code">
                                <img src="{qr_code_base64}" alt="QR Code">
                            </div>

                            <div class="instructions">
                                <h4><i class="fas fa-info-circle"></i> Инструкция по использованию:</h4>
                                <ul>
                                    <li>Сохраните этот email или сделайте скриншот</li>
                                    <li>При входе покажите QR-код сканеру</li>
                                    <li>Или назовите номер билета сотруднику</li>
                                    <li>Приходите за 30 минут до начала</li>
                                    <li>Имейте при себе документ, удостоверяющий личность</li>
                                </ul>
                            </div>

                            <div class="ticket-hash">
                                <strong>Защитный хеш:</strong><br>
                                {ticket_token}
                            </div>
                        </div>
                    </div>

                    <div class="ticket-footer">
                        <p>Этот билет является официальным документом. Не подлежит передаче третьим лицам.</p>
                        <p>В случае возникновения вопросов обращайтесь по email: support@tickets.ru</p>
                        <p style="margin-top: 15px; font-size: 12px; color: #999;">
                            Безопасность подтверждена: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}
                        </p>
                    </div>
                </div>
            </div>
        </body>
        </html>
        """


# Глобальный экземпляр
email_service = EmailService()