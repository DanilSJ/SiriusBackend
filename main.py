from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, HTTPException, status
import uvicorn
from fastapi.middleware.cors import CORSMiddleware
from api_v1.ticket.views import router as ticket_router
from api_v1.user.views import router as user_router
from fastapi.responses import JSONResponse
import redis
from datetime import datetime, timedelta
import os
from typing import Optional
import asyncio
import threading

# Конфигурация Redis
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", None)
REDIS_DB = int(os.getenv("REDIS_DB", 0))

# Конфигурация лимитов
RATE_LIMIT_REQUESTS = 5  # Максимальное количество запросов
RATE_LIMIT_WINDOW = 5  # Окно времени в секундах


class RateLimiter:
    def __init__(self):
        self.redis: Optional[redis.Redis] = None
        self._lock = threading.Lock()

    def connect(self):
        """Подключение к Redis"""
        try:
            with self._lock:
                self.redis = redis.Redis(
                    host=REDIS_HOST,
                    port=REDIS_PORT,
                    password=REDIS_PASSWORD,
                    db=REDIS_DB,
                    decode_responses=True,
                    socket_connect_timeout=5,
                    socket_timeout=5,
                    retry_on_timeout=True
                )
                # Проверяем соединение
                self.redis.ping()
                print("Redis connected successfully")
        except Exception as e:
            print(f"Redis connection error: {e}")
            # Если Redis недоступен, используем in-memory решение
            self.redis = None

    def disconnect(self):
        """Отключение от Redis"""
        if self.redis:
            self.redis.close()

    async def is_rate_limited(self, ip: str) -> bool:
        """
        Проверяет, превышен ли лимит запросов для IP
        Возвращает True если лимит превышен
        """
        if not self.redis:
            # Если Redis недоступен, пропускаем проверку
            return False

        try:
            # Получаем текущее время
            now = datetime.now()
            window_start = now - timedelta(seconds=RATE_LIMIT_WINDOW)

            # Генерируем ключ для IP
            key = f"rate_limit:{ip}"

            # Используем Redis pipeline для атомарности
            def check_and_increment():
                pipe = self.redis.pipeline()

                # Удаляем старые записи (старше окна времени)
                pipe.zremrangebyscore(
                    key,
                    0,
                    window_start.timestamp()
                )

                # Получаем количество запросов в текущем окне
                pipe.zcard(key)

                # Добавляем текущий запрос
                pipe.zadd(key, {str(now.timestamp()): now.timestamp()})

                # Устанавливаем TTL для автоматической очистки
                pipe.expire(key, RATE_LIMIT_WINDOW)

                # Выполняем все команды атомарно
                results = pipe.execute()

                return results[1]  # Количество запросов после удаления старых

            # Запускаем Redis операции в отдельном потоке, чтобы не блокировать event loop
            loop = asyncio.get_event_loop()
            request_count = await loop.run_in_executor(None, check_and_increment)

            # Если превышен лимит
            if request_count >= RATE_LIMIT_REQUESTS:
                return True

            return False

        except Exception as e:
            print(f"Rate limiter error: {e}")
            # В случае ошибки Redis, пропускаем ограничение
            return False


# Создаем глобальный экземпляр RateLimiter
rate_limiter = RateLimiter()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Контекстный менеджер для управления жизненным циклом приложения
    """
    # Запуск приложения
    print("Starting application...")

    # Подключаем Redis (синхронно, так как это быстро)
    await asyncio.get_event_loop().run_in_executor(None, rate_limiter.connect)

    yield

    # Остановка приложения
    print("Shutting down application...")

    # Отключаем Redis (синхронно)
    await asyncio.get_event_loop().run_in_executor(None, rate_limiter.disconnect)


app = FastAPI(
    lifespan=lifespan,
    title="Sirius API",
    description="API Sirius",
    version="0.1.0",
)


# Middleware для ограничения запросов
@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    """
    Middleware для ограничения количества запросов с одного IP
    """
    # Пропускаем OPTIONS запросы (CORS preflight)
    if request.method == "OPTIONS":
        return await call_next(request)

    # Получаем IP клиента
    client_ip = request.client.host
    if not client_ip:
        # Если не можем определить IP, используем заглушку
        client_ip = "unknown"

    # Проверяем, не превышен ли лимит
    if await rate_limiter.is_rate_limited(client_ip):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={
                "error": "Rate limit exceeded",
                "message": f"Too many requests. Maximum {RATE_LIMIT_REQUESTS} requests per {RATE_LIMIT_WINDOW} seconds",
                "retry_after": RATE_LIMIT_WINDOW
            },
            headers={
                "Retry-After": str(RATE_LIMIT_WINDOW),
                "X-RateLimit-Limit": str(RATE_LIMIT_REQUESTS),
                "X-RateLimit-Remaining": "0",
                "X-RateLimit-Reset": str(int((datetime.now() + timedelta(seconds=RATE_LIMIT_WINDOW)).timestamp()))
            }
        )

    # Продолжаем обработку запроса
    response = await call_next(request)

    # Добавляем заголовки с информацией о лимитах
    try:
        if rate_limiter.redis:
            key = f"rate_limit:{client_ip}"

            # Получаем количество оставшихся запросов
            def get_remaining():
                now = datetime.now()
                window_start = now - timedelta(seconds=RATE_LIMIT_WINDOW)

                pipe = rate_limiter.redis.pipeline()
                pipe.zremrangebyscore(key, 0, window_start.timestamp())
                pipe.zcard(key)
                results = pipe.execute()

                current_count = results[1]
                remaining = max(0, RATE_LIMIT_REQUESTS - current_count)
                return remaining

            loop = asyncio.get_event_loop()
            remaining = await loop.run_in_executor(None, get_remaining)

            response.headers["X-RateLimit-Limit"] = str(RATE_LIMIT_REQUESTS)
            response.headers["X-RateLimit-Remaining"] = str(remaining)
            response.headers["X-RateLimit-Reset"] = str(
                int((datetime.now() + timedelta(seconds=RATE_LIMIT_WINDOW)).timestamp()))
    except:
        pass

    return response


# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Явно добавляем OPTIONS маршруты для всех путей
@app.options("/{path:path}")
async def options_handler(path: str):
    return JSONResponse(
        content={"message": "CORS preflight"},
        headers={
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET, POST, PUT, DELETE, OPTIONS",
            "Access-Control-Allow-Headers": "*",
        }
    )


@app.options("/")
async def root_options():
    return JSONResponse(
        content={"message": "CORS preflight"},
        headers={
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET, POST, PUT, DELETE, OPTIONS",
            "Access-Control-Allow-Headers": "*",
        }
    )


# Подключаем роутеры
app.include_router(ticket_router, tags=["ticket"], prefix="/ticket")
app.include_router(user_router, tags=["user"], prefix="/user")

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=7777)