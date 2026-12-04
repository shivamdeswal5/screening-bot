"""SQLAlchemy implementation of the Unit of Work pattern."""

from types import TracebackType
from typing import Self

from sqlalchemy.orm import Session, sessionmaker

from resume_screening.infrastructure.db.repositories import (
    SqlAlchemyBatchRunRepository,
    SqlAlchemyCandidateRepository,
    SqlAlchemyColumnMappingRepository,
    SqlAlchemyJobRepository,
    SqlAlchemyOverrideRepository,
    SqlAlchemyResumeExtractRepository,
    SqlAlchemyScreeningResultRepository,
)


class SqlAlchemyUnitOfWork:
    """Manages a single SQLAlchemy session and transaction per use case."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        """Initialize with a SQLAlchemy session factory."""
        self._session_factory = session_factory
        self._session: Session | None = None
        self._jobs: SqlAlchemyJobRepository | None = None
        self._candidates: SqlAlchemyCandidateRepository | None = None
        self._column_mappings: SqlAlchemyColumnMappingRepository | None = None
        self._screening_results: SqlAlchemyScreeningResultRepository | None = (
            None
        )
        self._resume_extracts: SqlAlchemyResumeExtractRepository | None = None
        self._batch_runs: SqlAlchemyBatchRunRepository | None = None
        self._overrides: SqlAlchemyOverrideRepository | None = None

    @property
    def jobs(self) -> SqlAlchemyJobRepository:
        """Return the active job repository."""
        if self._jobs is None:
            msg = "UnitOfWork session is not active"
            raise RuntimeError(msg)
        return self._jobs

    @property
    def candidates(self) -> SqlAlchemyCandidateRepository:
        """Return the active candidate repository."""
        if self._candidates is None:
            msg = "UnitOfWork session is not active"
            raise RuntimeError(msg)
        return self._candidates

    @property
    def column_mappings(self) -> SqlAlchemyColumnMappingRepository:
        """Return the active column mapping repository."""
        if self._column_mappings is None:
            msg = "UnitOfWork session is not active"
            raise RuntimeError(msg)
        return self._column_mappings

    @property
    def screening_results(self) -> SqlAlchemyScreeningResultRepository:
        """Return the active screening result read repository."""
        if self._screening_results is None:
            msg = "UnitOfWork session is not active"
            raise RuntimeError(msg)
        return self._screening_results

    @property
    def resume_extracts(self) -> SqlAlchemyResumeExtractRepository:
        """Return the active resume extract repository."""
        if self._resume_extracts is None:
            msg = "UnitOfWork session is not active"
            raise RuntimeError(msg)
        return self._resume_extracts

    @property
    def batch_runs(self) -> SqlAlchemyBatchRunRepository:
        """Return the active batch run repository."""
        if self._batch_runs is None:
            msg = "UnitOfWork session is not active"
            raise RuntimeError(msg)
        return self._batch_runs

    @property
    def overrides(self) -> SqlAlchemyOverrideRepository:
        """Return the active HR override audit repository."""
        if self._overrides is None:
            msg = "UnitOfWork session is not active"
            raise RuntimeError(msg)
        return self._overrides

    def __enter__(self) -> Self:
        """Open a session and bind tenant-scoped repositories."""
        session = self._session_factory()
        self._session = session
        self._jobs = SqlAlchemyJobRepository(session)
        self._candidates = SqlAlchemyCandidateRepository(session)
        self._column_mappings = SqlAlchemyColumnMappingRepository(session)
        self._screening_results = SqlAlchemyScreeningResultRepository(session)
        self._resume_extracts = SqlAlchemyResumeExtractRepository(session)
        self._batch_runs = SqlAlchemyBatchRunRepository(session)
        self._overrides = SqlAlchemyOverrideRepository(session)
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        """Roll back on exception and always close the session."""
        del exc_val, exc_tb
        if self._session is None:
            return
        try:
            if exc_type is not None:
                self._session.rollback()
        finally:
            self._session.close()
            self._session = None
            self._jobs = None
            self._candidates = None
            self._column_mappings = None
            self._screening_results = None
            self._resume_extracts = None
            self._batch_runs = None
            self._overrides = None

    def commit(self) -> None:
        """Commit the active transaction."""
        if self._session is None:
            msg = "UnitOfWork session is not active"
            raise RuntimeError(msg)
        self._session.commit()

    def rollback(self) -> None:
        """Roll back the active transaction."""
        if self._session is None:
            msg = "UnitOfWork session is not active"
            raise RuntimeError(msg)
        self._session.rollback()
