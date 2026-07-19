from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from osa import config


class Base(DeclarativeBase):
    pass


engine = create_async_engine(config.DATABASE_URL)
Session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

if engine.dialect.name == 'sqlite':
    from sqlalchemy import event

    @event.listens_for(engine.sync_engine, 'connect')
    def _sqlite_fk_on(dbapi_conn, _record):
        cursor = dbapi_conn.cursor()
        cursor.execute('PRAGMA foreign_keys=ON')
        cursor.close()


async def init_db() -> None:
    from osa.db import models  # noqa: F401  (реєструє таблиці в Base.metadata)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def dispose() -> None:
    await engine.dispose()
