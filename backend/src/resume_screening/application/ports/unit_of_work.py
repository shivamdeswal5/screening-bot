"""Unit of Work port managing transactional repository boundaries."""

from types import TracebackType
from typing import Protocol, Self

from resume_screening.application.ports.batch_run_repository import (
    BatchRunRepository,
)
from resume_screening.application.ports.candidate_repository import (
    CandidateRepository,
)
from resume_screening.application.ports.column_mapping_repository import (
    ColumnMappingRepository,
)
from resume_screening.application.ports.job_repository import JobRepository
from resume_screening.application.ports.override_repository import (
    OverrideRepository,
)
from resume_screening.application.ports.resume_extract_repository import (
    ResumeExtractRepository,
)
from resume_screening.application.ports.screening_result_repository import (
    ScreeningResultRepository,
)


class UnitOfWork(Protocol):
    """Coordinates atomic multi-repository transactions."""

    @property
    def jobs(self) -> JobRepository:
        """Return the tenant-scoped job repository."""
        ...

    @property
    def candidates(self) -> CandidateRepository:
        """Return the tenant-scoped candidate repository."""
        ...

    @property
    def column_mappings(self) -> ColumnMappingRepository:
        """Return the tenant-scoped column mapping repository."""
        ...

    @property
    def screening_results(self) -> ScreeningResultRepository:
        """Return the tenant-scoped screening result read repository."""
        ...

    @property
    def resume_extracts(self) -> ResumeExtractRepository:
        """Return the tenant-scoped resume extract repository."""
        ...

    @property
    def batch_runs(self) -> BatchRunRepository:
        """Return the tenant-scoped batch run repository."""
        ...

    @property
    def overrides(self) -> OverrideRepository:
        """Return the tenant-scoped HR override audit repository."""
        ...

    def __enter__(self) -> Self:
        """Begin a transactional unit of work."""
        ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        """Roll back if an unhandled exception occurred and close session."""
        ...

    def commit(self) -> None:
        """Commit all staged changes in the current transaction."""
        ...

    def rollback(self) -> None:
        """Roll back all uncommitted changes in the current transaction."""
        ...
