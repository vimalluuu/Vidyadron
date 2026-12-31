import json

from fastapi import HTTPException
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.exam_schemas import AnswerUpdate


def active_lock_key(exam_id: int, user_id: int) -> str:
    return f"exam:{exam_id}:user:{user_id}:active"


def answers_key(attempt_id: int) -> str:
    return f"exam:attempt:{attempt_id}:answers"


async def acquire_lock(redis: Redis, key: str, attempt_id: int, ttl: int) -> bool:
    try:
        return bool(await redis.set(key, str(attempt_id), ex=max(1, ttl), nx=True))
    except RedisError as error:
        raise HTTPException(status_code=503, detail="Exam session store is unavailable") from error


async def release_lock(redis: Redis, key: str, attempt_id: int) -> None:
    try:
        await redis.eval(
            "if redis.call('get', KEYS[1]) == ARGV[1] then return redis.call('del', KEYS[1]) else return 0 end",
            1,
            key,
            str(attempt_id),
        )
    except RedisError as error:
        raise HTTPException(status_code=503, detail="Exam session store is unavailable") from error


async def read_answers(redis: Redis, attempt_id: int) -> dict[str, dict]:
    try:
        cached = await redis.get(answers_key(attempt_id))
    except RedisError as error:
        raise HTTPException(status_code=503, detail="Exam session store is unavailable") from error
    return json.loads(cached) if cached else {}


async def save_answers(
    redis: Redis, attempt_id: int, answers: list[AnswerUpdate], ttl: int, checkpoint: dict | None
) -> dict[str, dict]:
    cache_key = answers_key(attempt_id)
    current = await read_answers(redis, attempt_id) or dict(checkpoint or {})
    for answer in answers:
        current[str(answer.question_id)] = answer.model_dump()
    try:
        # Keep answers past the deadline so the timeout request can still grade them.
        await redis.set(cache_key, json.dumps(current), ex=max(1, ttl) + 86400)
    except RedisError as error:
        raise HTTPException(status_code=503, detail="Exam session store is unavailable") from error
    return current


async def clear_answers(redis: Redis, attempt_id: int) -> None:
    try:
        await redis.delete(answers_key(attempt_id))
    except RedisError as error:
        raise HTTPException(status_code=503, detail="Exam session store is unavailable") from error
