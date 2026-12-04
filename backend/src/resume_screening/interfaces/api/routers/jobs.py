"""Job templates, Excel preview/import/export, and results endpoints."""

import json
from dataclasses import replace
from pathlib import Path
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)

from resume_screening.application.ports import (
    ExcelParseError,
    ExcelReader,
    ExcelWriter,
    FileStorage,
    UnitOfWork,
)
from resume_screening.application.use_cases import (
    ExportResults,
    ImportCandidates,
    InvalidMappingError,
    JobNotFoundError,
    ManageRetention,
    PreviewExcelMapping,
    SourceWorkbookMissingError,
)
from resume_screening.domain.column_mapping import ColumnField
from resume_screening.domain.entities import (
    JobTemplate,
    ScreeningStatus,
    TenantContext,
)
from resume_screening.interfaces.api.dependencies import (
    get_current_context,
    get_excel_reader,
    get_excel_writer,
    get_file_storage,
    get_uow,
)
from resume_screening.interfaces.api.schemas import (
    CandidateResultResponse,
    ImportCandidatesResponse,
    JobCreateRequest,
    JobResponse,
    JobUpdateRequest,
    MappingPreviewResponse,
)

router = APIRouter(prefix="/jobs", tags=["jobs"])

_XLSX_MEDIA_TYPE = (
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
)


@router.post(
    "",
    response_model=JobResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_job(
    payload: JobCreateRequest,
    context: Annotated[TenantContext, Depends(get_current_context)],
    uow: Annotated[UnitOfWork, Depends(get_uow)],
) -> JobResponse:
    """Create a new job template with configurable competency lists."""
    job = JobTemplate(
        id=uuid4(),
        tenant_id=context.tenant_id,
        title=payload.title.strip(),
        must_have_competencies=tuple(payload.must_have_competencies),
        nice_to_have_competencies=tuple(payload.nice_to_have_competencies),
    )
    with uow as tx:
        tx.jobs.add(job)
        tx.commit()
        created = tx.jobs.get_by_id(context.tenant_id, job.id)
    return JobResponse.from_domain(created or job)


@router.get("", response_model=list[JobResponse])
def list_jobs(
    context: Annotated[TenantContext, Depends(get_current_context)],
    uow: Annotated[UnitOfWork, Depends(get_uow)],
) -> list[JobResponse]:
    """List all job templates for the active tenant."""
    with uow as tx:
        jobs = tx.jobs.list_all(context.tenant_id)
    return [JobResponse.from_domain(job) for job in jobs]


@router.get("/{job_id}", response_model=JobResponse)
def get_job(
    job_id: UUID,
    context: Annotated[TenantContext, Depends(get_current_context)],
    uow: Annotated[UnitOfWork, Depends(get_uow)],
) -> JobResponse:
    """Fetch a single job template by ID."""
    with uow as tx:
        job = tx.jobs.get_by_id(context.tenant_id, job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )
    return JobResponse.from_domain(job)


@router.patch("/{job_id}", response_model=JobResponse)
def update_job(
    job_id: UUID,
    payload: JobUpdateRequest,
    context: Annotated[TenantContext, Depends(get_current_context)],
    uow: Annotated[UnitOfWork, Depends(get_uow)],
) -> JobResponse:
    """Update a job template's title or competency lists."""
    with uow as tx:
        existing = tx.jobs.get_by_id(context.tenant_id, job_id)
        if existing is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Job not found",
            )
        updated_job = replace(
            existing,
            title=(
                payload.title.strip()
                if payload.title is not None
                else existing.title
            ),
            must_have_competencies=(
                tuple(payload.must_have_competencies)
                if payload.must_have_competencies is not None
                else existing.must_have_competencies
            ),
            nice_to_have_competencies=(
                tuple(payload.nice_to_have_competencies)
                if payload.nice_to_have_competencies is not None
                else existing.nice_to_have_competencies
            ),
        )
        saved = tx.jobs.update(updated_job)
        tx.commit()
    return JobResponse.from_domain(saved or updated_job)


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job(
    job_id: UUID,
    context: Annotated[TenantContext, Depends(get_current_context)],
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    file_storage: Annotated[FileStorage, Depends(get_file_storage)],
) -> Response:
    """Delete a job, its candidates/results, and stored Excel file."""
    use_case = ManageRetention(uow, file_storage=file_storage)
    try:
        use_case.delete_job(context, job_id=job_id)
    except JobNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{job_id}/preview-mapping", response_model=MappingPreviewResponse)
async def preview_excel_mapping(
    job_id: UUID,
    context: Annotated[TenantContext, Depends(get_current_context)],
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    excel_reader: Annotated[ExcelReader, Depends(get_excel_reader)],
    file: Annotated[UploadFile, File()],
    sheet_name: Annotated[str | None, Form()] = None,
) -> MappingPreviewResponse:
    """Inspect an uploaded Excel sheet and suggest column mappings."""
    with uow as tx:
        if tx.jobs.get_by_id(context.tenant_id, job_id) is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Job not found",
            )

    workbook_bytes = await file.read()
    use_case = PreviewExcelMapping(excel_reader, uow)
    try:
        preview = use_case.execute(
            context,
            workbook_bytes,
            sheet_name=sheet_name,
        )
    except ExcelParseError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return MappingPreviewResponse(
        sheet_names=list(preview.sheet_names),
        selected_sheet=preview.selected_sheet,
        header_row_index=preview.header_row_index,
        headers=list(preview.headers),
        sample_rows=list(preview.sample_rows),
        layout_signature=preview.layout_signature,
        suggested_mapping=dict(preview.suggested_mapping),
        unmapped_headers=list(preview.unmapped_headers),
        missing_required=list(preview.missing_required),
        saved_mapping_applied=preview.saved_mapping_applied,
        saved_mapping_name=preview.saved_mapping_name,
    )


@router.post(
    "/{job_id}/import",
    response_model=ImportCandidatesResponse,
    status_code=status.HTTP_201_CREATED,
)
async def import_candidates(
    job_id: UUID,
    context: Annotated[TenantContext, Depends(get_current_context)],
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    excel_reader: Annotated[ExcelReader, Depends(get_excel_reader)],
    file_storage: Annotated[FileStorage, Depends(get_file_storage)],
    file: Annotated[UploadFile, File()],
    sheet_name: Annotated[str, Form()],
    header_row_index: Annotated[int, Form(ge=1)],
    mapping_json: Annotated[str, Form()],
    save_mapping: Annotated[bool, Form()] = True,
    mapping_name: Annotated[str | None, Form()] = None,
) -> ImportCandidatesResponse:
    """Import candidates using confirmed column mapping and save workbook."""
    confirmed_mapping = _parse_mapping_json(mapping_json)
    workbook_bytes = await file.read()
    safe_name = Path(file.filename or "candidates.xlsx").name

    use_case = ImportCandidates(
        excel_reader,
        uow,
        file_storage=file_storage,
    )
    try:
        result = use_case.execute(
            context,
            job_id=job_id,
            workbook_bytes=workbook_bytes,
            sheet_name=sheet_name,
            header_row_index=header_row_index,
            confirmed_mapping=confirmed_mapping,
            save_mapping=save_mapping,
            mapping_name=mapping_name,
            source_filename=safe_name,
        )
    except JobNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except (ExcelParseError, InvalidMappingError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return ImportCandidatesResponse(
        job_id=result.job_id,
        imported_count=result.imported_count,
        layout_signature=result.layout_signature,
        mapping_saved=result.mapping_saved,
    )


@router.get("/{job_id}/export")
def export_results(
    job_id: UUID,
    context: Annotated[TenantContext, Depends(get_current_context)],
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    excel_writer: Annotated[ExcelWriter, Depends(get_excel_writer)],
    file_storage: Annotated[FileStorage, Depends(get_file_storage)],
) -> Response:
    """Download original Excel workbook with screening columns appended."""
    with uow as tx:
        job = tx.jobs.get_by_id(context.tenant_id, job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )

    use_case = ExportResults(excel_writer, uow, file_storage=file_storage)
    try:
        exported_bytes = use_case.execute(context, job_id=job_id)
    except (JobNotFoundError, SourceWorkbookMissingError) as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ExcelParseError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    base_name = Path(job.source_filename or "candidates.xlsx").name
    safe_download = base_name.replace('"', "")
    return Response(
        content=exported_bytes,
        media_type=_XLSX_MEDIA_TYPE,
        headers={
            "Content-Disposition": (
                f'attachment; filename="screened_{safe_download}"'
            )
        },
    )


@router.get("/{job_id}/results", response_model=list[CandidateResultResponse])
def list_job_results(
    job_id: UUID,
    context: Annotated[TenantContext, Depends(get_current_context)],
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    status_filter: Annotated[
        ScreeningStatus | None,
        Query(alias="status"),
    ] = None,
    min_score: Annotated[int | None, Query(alias="minScore", ge=0, le=100)] = (
        None
    ),
    search: Annotated[str | None, Query()] = None,
) -> list[CandidateResultResponse]:
    """Return ranked, filtered candidate screening results for a job."""
    with uow as tx:
        if tx.jobs.get_by_id(context.tenant_id, job_id) is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Job not found",
            )
        views = tx.screening_results.list_results_by_job(
            context.tenant_id,
            job_id,
            status=status_filter,
            min_score=min_score,
            search=search,
        )
    return [CandidateResultResponse.from_domain(view) for view in views]


def _parse_mapping_json(mapping_json: str) -> dict[ColumnField, str]:
    """Parse confirmed JSON mapping string into typed ColumnField keys."""
    try:
        raw = json.loads(mapping_json)
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid mapping_json JSON payload",
        ) from exc

    if not isinstance(raw, dict):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="mapping_json must be a JSON object",
        )

    parsed: dict[ColumnField, str] = {}
    for key, value in raw.items():
        try:
            field_name = ColumnField(str(key))
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unknown mapping field: {key}",
            ) from exc
        if not isinstance(value, str):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Mapped header for {key} must be a string",
            )
        parsed[field_name] = value
    return parsed
