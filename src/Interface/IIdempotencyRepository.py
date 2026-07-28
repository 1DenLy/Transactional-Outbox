from abc import ABC, abstractmethod
from datetime import datetime
from src.db.models import IdempotencyKey


class IIdempotencyRepository(ABC):

    @abstractmethod
    async def try_create_key(
        self,
        idempotency_key: str,  # X-Idempotency-Key from request header
        expires_at: datetime,  # Time to live for idempotency key
    ) -> IdempotencyKey | None:
        """Попытка атомарно создать ключ идемпотентности."""
        pass

    @abstractmethod
    async def get_key(self, idempotency_key: str) -> IdempotencyKey | None:
        """Получить существующий ключ идемпотентности."""
        pass
