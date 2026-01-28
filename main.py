from contextlib import asynccontextmanager
from fastapi import FastAPI
import uvicorn
from api_v1.ticket.views import router as ticket_router
from api_v1.user.views import router as user_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    yield


app = FastAPI(
    lifespan=lifespan,
    title="Sirius API",
    description="API Sirius",
    version="0.1.0",
)

app.include_router(ticket_router)
app.include_router(user_router)

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=7777)