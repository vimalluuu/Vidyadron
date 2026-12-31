from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.config import FRONTEND_ORIGIN
from app.database import engine
from app.exam_routes import router as exam_router
from app.redis_client import redis_client
from app.routes import router
from app.sports import router as sports_router
from app.commerce import router as commerce_router
from app.public import router as public_router
from app.publications import router as publications_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    await redis_client.aclose()
    await engine.dispose()


app = FastAPI(title="Vidyadron API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_ORIGIN],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)
app.include_router(exam_router)
app.include_router(sports_router)
app.include_router(commerce_router)
app.include_router(public_router)
app.include_router(publications_router)


@app.exception_handler(RequestValidationError)
async def validation_error(_, exc: RequestValidationError):
    # A failed form validator can otherwise echo the entire password and verification code.
    return JSONResponse(status_code=422, content={"detail": [
        {key: error[key] for key in ("type", "loc", "msg")} for error in exc.errors()
    ]})


@app.get("/health")
async def health() -> dict[str, str]:
    async with engine.connect() as connection:
        await connection.execute(text("SELECT 1"))
    return {"status": "ok"}
