from abc import ABC, abstractmethod
from src.db.models import OutboxEvent


class IOutboxRepository(ABC):

    @abstractmethod
    async def save_event(self, event: OutboxEvent) -> None:
        """Сохранить событие Outbox."""
        pass