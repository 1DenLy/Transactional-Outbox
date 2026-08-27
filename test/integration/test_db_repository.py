from sqlalchemy.exc import IntegrityError
import pytest, pytest_asyncio

from src.db.repository import IdempotencyRepository, OutboxRepository
from src.db.models import OutboxEvent

from datetime import datetime, timedelta, timezone



async def test_try_create_key_creates_record(db_session):
    """
    Test idempotency create key 
    """
    repo=IdempotencyRepository(session=db_session)
    
    key_value = "order-121"
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=15)

    created_key = await repo.try_create_key(
        idempotency_key=key_value,
        expires_at=expires_at
    )

    assert created_key is not None
    assert created_key.key == key_value
    assert created_key.status == "PROCESSING"
    assert created_key.expires_at == expires_at

    
async def test_isolation_event(session_factory):
    """
    Проверяет изоляцию транзакций: пока Сессия 1 не закоммитила событие,
    Сессия 2 его не видит. После commit() событие становится видимым.
    """
    from sqlalchemy import select

    async with session_factory() as session_1, session_factory() as session_2:
        repo_1 = OutboxRepository(session=session_1)

        # 1. Сохраняем событие в Сессии 1 (делает flush(), но НЕ commit())
        event = OutboxEvent(
            event_type="ORDER_CREATED",
            payload={"order_id": 123},
        )
        await repo_1.save_event(event)

        # 2. Проверяем в Сессии 2: событие еще не должно быть видно из-за изоляции транзакций (Read Committed)
        result_before_commit = await session_2.execute(select(OutboxEvent))
        events_before_commit = result_before_commit.scalars().all()
        assert len(events_before_commit) == 0

        # 3. Фиксируем транзакцию в Сессии 1
        await session_1.commit()

        # 4. Проверяем в Сессии 2 снова: теперь событие видно
        result_after_commit = await session_2.execute(select(OutboxEvent))
        events_after_commit = result_after_commit.scalars().all()
        assert len(events_after_commit) == 1
        assert events_after_commit[0].event_type == "ORDER_CREATED"


async def test_break_transaction(db_session):

    idem_repo = IdempotencyRepository(session=db_session)
    outbox_repo = OutboxRepository(session=db_session)

    key_value = "order-121"
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=15)

    created_key = await idem_repo.try_create_key(
        idempotency_key=key_value,
        expires_at=expires_at
    )

    assert created_key is not None


    # Нам нужно вызвать IntegrityError.
    # В модели OutboxEvent поле event_type объявлено как nullable=False.
    # Если мы попытаемся сохранить событие с event_type=None, БД вернет ошибку NotNullViolation/IntegrityError при коммите или flush.
    event = OutboxEvent(
        event_type=None, # type: ignore
        payload={"order_id": 123},
    )

    with pytest.raises(IntegrityError):
        await outbox_repo.save_event(event)

    # rollback
    await db_session.rollback()

    # SELECT * FROM outbox_events; 
    from sqlalchemy import select

    result = await db_session.execute(select(OutboxEvent))
    events = result.scalars().all()
    assert len(events) == 0

    assert (await idem_repo.get_key(key_value)) is None