import os


DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://vidyadron:vidyadron@localhost:5434/vidyadron",
)
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+asyncpg://", 1)
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://", 1)

JWT_SECRET = os.getenv("JWT_SECRET", "local-development-secret-change-me")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "60"))
COOKIE_SECURE = os.getenv("APP_ENV", "development") == "production"
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:3000")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6380/0")
if COOKIE_SECURE and (len(JWT_SECRET) < 32 or JWT_SECRET in {
    "local-development-secret-change-me", "replace-with-a-long-random-secret"
}):
    raise RuntimeError("Set a private JWT_SECRET of at least 32 characters before deploying")
