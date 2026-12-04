"""Screening batch run trigger and progress status endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from resume_screening.application.ports import TaskDispatcher, UnitOfWork
from resume_screening.application.use_cases import (
    JobNotFoundError,
    StartScreeningBatch,
)
from resume_screening.domain.entities import TenantContext
from resume_screening.interfaces.api.dependencies import (
    get_current_context,
    get_task_dispatcher,
    get_uow,
)
from resume_screening.interfaces.api.schemas import (
    BatchRunResponse,
    StartRunRequest,
)

router = APIRouter(tags=["runs"])


@router.post(
    "/jobs/{job_id}/runs",
    response_model=BatchRunResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def start_screening_run(
    job_id: UUID,
    context: Annotated[TenantContext, Depends(get_current_context)],
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    dispatcher: Annotated[TaskDispatcher, Depends(get_task_dispatcher)],
    payload: StartRunRequest | None = None,
) -> BatchRunResponse:
    """Start or resume an asynchronous screening batch for a job."""
    resume_only = payload.resume_only if payload is not None else True
    use_case = StartScreeningBatch(uow, dispatcher)
    try:
        batch = use_case.execute(
            context,
            job_id=job_id,
            resume_only=resume_only,
        )
    except JobNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return BatchRunResponse.from_domain(batch)


@router.get("/runs/{batch_run_id}", response_model=BatchRunResponse)
def get_run_status(
    batch_run_id: UUID,
    context: Annotated[TenantContext, Depends(get_current_context)],
    uow: Annotated[UnitOfWork, Depends(get_uow)],
) -> BatchRunResponse:
    """Return progress and outcome counts for a batch screening run."""
    with uow as tx:
        batch = tx.batch_runs.get_by_id(context.tenant_id, batch_run_id)
    if batch is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Batch run not found",
        )
    return BatchRunResponse.from_domain(batch)
