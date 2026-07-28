from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from src.db.models import IdempotencyKey, OutboxEvent



from src.Interface.IIdempotencyRepository import IIdempotencyRepository
from src.Interface.IOutboxRepository import IOutboxRepository


class BaseRepository:
    def __init__(self, session: AsyncSession):
        self.session = session


class IdempotencyRepository(BaseRepository, IIdempotencyRepository):

    async def try_create_key(
        self,
        idempotency_key: str,  # X-Idempotency-Key from request header
        expires_at: datetime,  # Time to live for idempotency key
    ) -> IdempotencyKey | None:
        # 1. Пытаемся вставить новый ключ.
        insert_stmt = (
            insert(IdempotencyKey)
            .values(  # Передаем значения для нового IdempotencyKey
                key=idempotency_key,
                status="PROCESSING",
                expires_at=expires_at,
            )
            .on_conflict_do_nothing(index_elements=["key"])  # Если ключ уже существует, то он просто будет проигнорирован
            .returning(IdempotencyKey)  # Возвращаем созданный IdempotencyKey или же None, если он уже существовал
        )
        
        result = await self.session.execute(insert_stmt)
        return result.scalar_one_or_none()

    async def get_key(self, idempotency_key: str) -> IdempotencyKey | None:
        # 2. Если insert_stmt вернул None, значит такой ключ уже существует.
        # В этом случае мы просто загружаем его из базы данных.
        select_query = select(IdempotencyKey).where(IdempotencyKey.key == idempotency_key)
        
        existing_result = await self.session.execute(select_query)
        
        return existing_result.scalar_one_or_none()  # Возвращаем существующий ключ.

        
        

class OutboxRepository(BaseRepository, IOutboxRepository):

    async def save_event(self, event: OutboxEvent) -> None:
        # 3. Если ключ новый — Устанавливаем статус PENDING.
        event.status = "PENDING"  
        self.session.add(event)  # Добавляем в сессию.

        # Выполняем flush(), чтобы СУБД сгенерировала ID и заполнила поля (например UUIDv7).
        # без фиксации (commit) всей транзакции.
        await self.session.flush()