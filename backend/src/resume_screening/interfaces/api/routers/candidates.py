"""Candidate HR status override and audit log endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from resume_screening.application.ports import UnitOfWork
from resume_screening.application.use_cases import (
    CandidateNotFoundError,
    InvalidOverrideNoteError,
    OverrideCandidateStatus,
)
from resume_screening.domain.entities import TenantContext
from resume_screening.interfaces.api.dependencies import (
    get_current_context,
    get_uow,
)
from resume_screening.interfaces.api.schemas import (
    OverrideRequest,
    OverrideResponse,
)

router = APIRouter(prefix="/candidates", tags=["candidates"])


@router.post(
    "/{candidate_id}/override",
    response_model=OverrideResponse,
    status_code=status.HTTP_201_CREATED,
)
def override_candidate_status(
    candidate_id: UUID,
    payload: OverrideRequest,
    context: Annotated[TenantContext, Depends(get_current_context)],
    uow: Annotated[UnitOfWork, Depends(get_uow)],
) -> OverrideResponse:
    """Manually override a candidate's screening status with an audit note."""
    use_case = OverrideCandidateStatus(uow)
    try:
        record = use_case.execute(
            context,
            candidate_id=candidate_id,
            new_status=payload.new_status,
            note=payload.note,
        )
    except CandidateNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except InvalidOverrideNoteError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    return OverrideResponse.from_domain(record)


@router.get("/{candidate_id}/overrides", response_model=list[OverrideResponse])
def list_candidate_overrides(
    candidate_id: UUID,
    context: Annotated[TenantContext, Depends(get_current_context)],
    uow: Annotated[UnitOfWork, Depends(get_uow)],
) -> list[OverrideResponse]:
    """List HR status override history for a candidate."""
    with uow as tx:
        if tx.candidates.get_by_id(context.tenant_id, candidate_id) is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Candidate not found",
            )
        records = tx.overrides.list_by_candidate(
            context.tenant_id,
            candidate_id,
        )
    return [OverrideResponse.from_domain(record) for record in records]
