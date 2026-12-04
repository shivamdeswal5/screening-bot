"""Saved Excel column mapping template endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends

from resume_screening.application.ports import UnitOfWork
from resume_screening.domain.entities import TenantContext
from resume_screening.interfaces.api.dependencies import (
    get_current_context,
    get_uow,
)
from resume_screening.interfaces.api.schemas import ColumnMappingResponse

router = APIRouter(prefix="/column-mappings", tags=["column-mappings"])


@router.get("", response_model=list[ColumnMappingResponse])
def list_saved_column_mappings(
    context: Annotated[TenantContext, Depends(get_current_context)],
    uow: Annotated[UnitOfWork, Depends(get_uow)],
) -> list[ColumnMappingResponse]:
    """List saved Excel column mapping templates for the active tenant."""
    with uow as tx:
        templates = tx.column_mappings.list_all(context.tenant_id)
    return [
        ColumnMappingResponse(
            id=template.id,
            layout_signature=template.layout_signature,
            name=template.name,
            sheet_name=template.sheet_name,
            header_row_index=template.header_row_index,
            mapping=dict(template.mapping),
        )
        for template in templates
    ]
