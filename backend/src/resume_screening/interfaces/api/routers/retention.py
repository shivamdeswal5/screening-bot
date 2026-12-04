"""Data retention purge endpoint."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from resume_screening.application.ports import FileStorage, UnitOfWork
from resume_screening.application.use_cases import ManageRetention
from resume_screening.config.settings import Settings
from resume_screening.domain.entities import TenantContext
from resume_screening.interfaces.api.dependencies import (
    get_app_settings,
    get_current_context,
    get_file_storage,
    get_uow,
)
from resume_screening.interfaces.api.schemas import RetentionPurgeResponse

router = APIRouter(prefix="/retention", tags=["retention"])


@router.post("/purge", response_model=RetentionPurgeResponse)
def purge_expired_data(
    context: Annotated[TenantContext, Depends(get_current_context)],
    settings: Annotated[Settings, Depends(get_app_settings)],
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    file_storage: Annotated[FileStorage, Depends(get_file_storage)],
    retention_days: Annotated[
        int | None,
        Query(alias="retentionDays", ge=1),
    ] = None,
) -> RetentionPurgeResponse:
    """Delete jobs and stored Excel files older than retention_days."""
    days = (
        retention_days
        if retention_days is not None
        else settings.retention_days
    )
    use_case = ManageRetention(uow, file_storage=file_storage)
    result = use_case.purge_expired(context, retention_days=days)
    return RetentionPurgeResponse(
        deleted_jobs_count=result.deleted_jobs_count,
        cutoff=result.cutoff,
    )
