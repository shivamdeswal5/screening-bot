"""FastAPI dependency providers including the tenant/user context seam."""

from collections.abc import Iterator
from typing import Annotated, cast

from fastapi import Depends, Request
from redis import Redis
from sqlalchemy.orm import Session, sessionmaker

from resume_screening.application.ports import (
    ExcelReader,
    ExcelWriter,
    FileStorage,
    TaskDispatcher,
    UnitOfWork,
)
from resume_screening.config.settings import Settings, get_settings
from resume_screening.domain.entities.tenant_context import TenantContext
from resume_screening.infrastructure.db.unit_of_work import SqlAlchemyUnitOfWork
from resume_screening.infrastructure.excel import (
    OpenpyxlExcelReader,
    OpenpyxlExcelWriter,
)


def get_app_settings(request: Request) -> Settings:
    """Return application settings bound to the running FastAPI app."""
    settings = getattr(request.app.state, "settings", None)
    if isinstance(settings, Settings):
        return settings
    return get_settings()


def get_current_context(
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> TenantContext:
    """Return the active tenant and user context for the request.

    Currently returns the configured single-tenant default. Future auth
    plugs in here without changing application use cases or repositories.
    """
    return TenantContext(
        tenant_id=settings.default_tenant_id,
        user_id=settings.default_user_id,
    )


def get_db_session(request: Request) -> Iterator[Session]:
    """Yield a SQLAlchemy session per request and close it afterwards."""
    factory = cast(
        sessionmaker[Session],
        request.app.state.session_factory,
    )
    session = factory()
    try:
        yield session
    finally:
        session.close()


def get_redis_client(request: Request) -> Redis:
    """Return the shared Redis client stored on application state."""
    return cast(Redis, request.app.state.redis_client)


def get_uow(request: Request) -> UnitOfWork:
    """Build a request-scoped SqlAlchemyUnitOfWork."""
    factory = cast(
        sessionmaker[Session],
        request.app.state.session_factory,
    )
    return SqlAlchemyUnitOfWork(factory)


def get_file_storage(request: Request) -> FileStorage:
    """Return the configured FileStorage adapter from app state."""
    return cast(FileStorage, request.app.state.file_storage)


def get_task_dispatcher(request: Request) -> TaskDispatcher:
    """Return the configured TaskDispatcher adapter from app state."""
    return cast(TaskDispatcher, request.app.state.task_dispatcher)


def get_excel_reader() -> ExcelReader:
    """Return the ExcelReader adapter."""
    return OpenpyxlExcelReader()


def get_excel_writer() -> ExcelWriter:
    """Return the ExcelWriter adapter."""
    return OpenpyxlExcelWriter()
