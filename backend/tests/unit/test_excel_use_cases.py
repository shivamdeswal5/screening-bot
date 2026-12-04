"""Unit tests for PreviewExcelMapping, ImportCandidates, and ExportResults."""

from collections.abc import Sequence
from datetime import datetime
from io import BytesIO
from types import TracebackType
from typing import Self
from uuid import UUID, uuid4

import openpyxl
import pytest

from resume_screening.application.ports.resume_extract_repository import (
    ResumeExtractRecord,
)
from resume_screening.application.use_cases import (
    ExportResults,
    ImportCandidates,
    InvalidMappingError,
    JobNotFoundError,
    PreviewExcelMapping,
)
from resume_screening.domain.column_mapping import (
    ColumnField,
    compute_layout_signature,
)
from resume_screening.domain.entities import (
    BatchRun,
    Candidate,
    CandidateExportRecord,
    CandidateResultView,
    ColumnMappingTemplate,
    JobTemplate,
    OverrideRecord,
    ScreeningOutcomeRecord,
    ScreeningStatus,
    TenantContext,
)
from resume_screening.infrastructure.excel import (
    OpenpyxlExcelReader,
    OpenpyxlExcelWriter,
)


class _FakeJobRepo:
    def __init__(self) -> None:
        self.items: dict[tuple[str, UUID], JobTemplate] = {}

    def get_by_id(self, tenant_id: str, job_id: UUID) -> JobTemplate | None:
        return self.items.get((tenant_id, job_id))

    def list_all(self, tenant_id: str) -> tuple[JobTemplate, ...]:
        return tuple(
            job for (tid, _), job in self.items.items() if tid == tenant_id
        )

    def add(self, job: JobTemplate) -> None:
        self.items[(job.tenant_id, job.id)] = job

    def update(self, job: JobTemplate) -> JobTemplate | None:
        if (job.tenant_id, job.id) not in self.items:
            return None
        self.items[(job.tenant_id, job.id)] = job
        return job

    def delete(self, tenant_id: str, job_id: UUID) -> JobTemplate | None:
        return self.items.pop((tenant_id, job_id), None)

    def list_expired(
        self,
        tenant_id: str,
        cutoff: datetime,
    ) -> tuple[JobTemplate, ...]:
        del tenant_id, cutoff
        return ()


class _FakeCandidateRepo:
    def __init__(self) -> None:
        self.items: list[Candidate] = []

    def add_many(self, candidates: Sequence[Candidate]) -> None:
        self.items.extend(candidates)

    def get_by_id(
        self,
        tenant_id: str,
        candidate_id: UUID,
    ) -> Candidate | None:
        for c in self.items:
            if c.tenant_id == tenant_id and c.id == candidate_id:
                return c
        return None

    def list_by_job(
        self,
        tenant_id: str,
        job_id: UUID,
    ) -> tuple[Candidate, ...]:
        return tuple(
            c
            for c in self.items
            if c.tenant_id == tenant_id and c.job_id == job_id
        )

    def list_unscreened_ids_by_job(
        self,
        tenant_id: str,
        job_id: UUID,
    ) -> tuple[UUID, ...]:
        return tuple(
            c.id
            for c in self.items
            if c.tenant_id == tenant_id and c.job_id == job_id
        )


class _FakeColumnMappingRepo:
    def __init__(self) -> None:
        self.items: dict[tuple[str, str], ColumnMappingTemplate] = {}

    def get_by_signature(
        self,
        tenant_id: str,
        layout_signature: str,
    ) -> ColumnMappingTemplate | None:
        return self.items.get((tenant_id, layout_signature))

    def list_all(self, tenant_id: str) -> tuple[ColumnMappingTemplate, ...]:
        return tuple(
            tpl for (tid, _), tpl in self.items.items() if tid == tenant_id
        )

    def upsert(self, template: ColumnMappingTemplate) -> ColumnMappingTemplate:
        self.items[(template.tenant_id, template.layout_signature)] = template
        return template


class _FakeScreeningResultRepo:
    def __init__(self) -> None:
        self.records: dict[
            tuple[str, UUID], tuple[CandidateExportRecord, ...]
        ] = {}
        self.outcomes: dict[UUID, ScreeningOutcomeRecord] = {}

    def upsert_result(self, outcome: ScreeningOutcomeRecord) -> None:
        self.outcomes[outcome.candidate_id] = outcome

    def get_candidate_result(
        self,
        tenant_id: str,
        candidate_id: UUID,
    ) -> CandidateResultView | None:
        del tenant_id, candidate_id
        return None

    def list_results_by_job(
        self,
        tenant_id: str,
        job_id: UUID,
        *,
        status: ScreeningStatus | None = None,
        min_score: int | None = None,
        search: str | None = None,
    ) -> tuple[CandidateResultView, ...]:
        del tenant_id, job_id, status, min_score, search
        return ()

    def list_export_records_by_job(
        self,
        tenant_id: str,
        job_id: UUID,
    ) -> tuple[CandidateExportRecord, ...]:
        return self.records.get((tenant_id, job_id), ())


class _FakeResumeExtractRepo:
    def __init__(self) -> None:
        self.items: dict[UUID, ResumeExtractRecord] = {}

    def get_by_content_hash(
        self,
        tenant_id: str,
        content_hash: str,
    ) -> ResumeExtractRecord | None:
        for record in self.items.values():
            if (
                record.tenant_id == tenant_id
                and record.content_hash == content_hash
            ):
                return record
        return None

    def upsert_for_candidate(self, record: ResumeExtractRecord) -> None:
        self.items[record.candidate_id] = record


class _FakeBatchRunRepo:
    def __init__(self) -> None:
        self.items: dict[UUID, BatchRun] = {}

    def add(self, batch_run: BatchRun) -> None:
        self.items[batch_run.id] = batch_run

    def get_by_id(self, tenant_id: str, batch_run_id: UUID) -> BatchRun | None:
        batch = self.items.get(batch_run_id)
        if batch is not None and batch.tenant_id == tenant_id:
            return batch
        return None

    def sync_progress(
        self,
        tenant_id: str,
        batch_run_id: UUID,
    ) -> BatchRun | None:
        return self.get_by_id(tenant_id, batch_run_id)


class _FakeOverrideRepo:
    def __init__(self) -> None:
        self.items: list[OverrideRecord] = []

    def add(self, override: OverrideRecord) -> None:
        self.items.append(override)

    def list_by_candidate(
        self,
        tenant_id: str,
        candidate_id: UUID,
    ) -> tuple[OverrideRecord, ...]:
        return tuple(
            o
            for o in self.items
            if o.tenant_id == tenant_id and o.candidate_id == candidate_id
        )


class _FakeUnitOfWork:
    def __init__(self) -> None:
        self.jobs = _FakeJobRepo()
        self.candidates = _FakeCandidateRepo()
        self.column_mappings = _FakeColumnMappingRepo()
        self.screening_results = _FakeScreeningResultRepo()
        self.resume_extracts = _FakeResumeExtractRepo()
        self.batch_runs = _FakeBatchRunRepo()
        self.overrides = _FakeOverrideRepo()
        self.committed = False
        self.rolled_back = False

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        del exc_val, exc_tb
        if exc_type is not None:
            self.rollback()

    def commit(self) -> None:
        self.committed = True

    def rollback(self) -> None:
        self.rolled_back = True


def _make_workbook_bytes() -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Candidates"
    ws.append(["Candidate Name", "Reach Out", "Portfolio PDF"])
    ws.append(
        [
            "Fake Candidate",
            "fake@example.com",
            "https://drive.google.com/file/d/fake_1/view",
        ]
    )
    buf = BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()


def test_preview_uses_saved_mapping_when_present_for_tenant() -> None:
    uow = _FakeUnitOfWork()
    reader = OpenpyxlExcelReader()
    workbook_bytes = _make_workbook_bytes()
    headers = ("Candidate Name", "Reach Out", "Portfolio PDF")
    sig = compute_layout_signature(headers)
    saved = ColumnMappingTemplate(
        id=uuid4(),
        tenant_id="zemonk",
        layout_signature=sig,
        mapping={
            ColumnField.NAME: "Candidate Name",
            ColumnField.EMAIL: "Reach Out",
            ColumnField.RESUME_URL: "Portfolio PDF",
        },
        header_row_index=1,
        sheet_name="Candidates",
        name="Campus Custom Layout",
    )
    uow.column_mappings.upsert(saved)

    use_case = PreviewExcelMapping(reader, uow)
    result = use_case.execute(
        TenantContext(tenant_id="zemonk", user_id="hr-default"),
        workbook_bytes,
    )

    assert result.saved_mapping_applied is True
    assert result.saved_mapping_name == "Campus Custom Layout"
    assert result.suggested_mapping[ColumnField.RESUME_URL] == "Portfolio PDF"
    assert result.missing_required == ()


def test_preview_isolates_saved_mapping_by_tenant() -> None:
    uow = _FakeUnitOfWork()
    reader = OpenpyxlExcelReader()
    workbook_bytes = _make_workbook_bytes()
    sig = compute_layout_signature(
        ("Candidate Name", "Reach Out", "Portfolio PDF")
    )
    uow.column_mappings.upsert(
        ColumnMappingTemplate(
            id=uuid4(),
            tenant_id="other-tenant",
            layout_signature=sig,
            mapping={ColumnField.RESUME_URL: "Portfolio PDF"},
        )
    )

    use_case = PreviewExcelMapping(reader, uow)
    result = use_case.execute(
        TenantContext(tenant_id="zemonk", user_id="hr-default"),
        workbook_bytes,
    )

    assert result.saved_mapping_applied is False
    assert result.missing_required == (ColumnField.RESUME_URL,)


def test_import_candidates_persists_candidates_and_saves_mapping() -> None:
    uow = _FakeUnitOfWork()
    job_id = uuid4()
    context = TenantContext(tenant_id="zemonk", user_id="hr-default")
    uow.jobs.add(JobTemplate(id=job_id, tenant_id="zemonk", title="SDE Intern"))
    workbook_bytes = _make_workbook_bytes()

    use_case = ImportCandidates(OpenpyxlExcelReader(), uow)
    result = use_case.execute(
        context,
        job_id=job_id,
        workbook_bytes=workbook_bytes,
        sheet_name="Candidates",
        header_row_index=1,
        confirmed_mapping={
            ColumnField.NAME: "Candidate Name",
            ColumnField.EMAIL: "Reach Out",
            ColumnField.RESUME_URL: "Portfolio PDF",
        },
        save_mapping=True,
        mapping_name="Campus Custom",
    )

    assert uow.committed is True
    assert result.imported_count == 1
    assert result.mapping_saved is True
    saved_candidates = uow.candidates.list_by_job("zemonk", job_id)
    assert len(saved_candidates) == 1
    assert saved_candidates[0].excel_row_number == 2
    assert saved_candidates[0].contact.email == "fake@example.com"


def test_import_candidates_rejects_missing_job_or_invalid_mapping() -> None:
    uow = _FakeUnitOfWork()
    context = TenantContext(tenant_id="zemonk", user_id="hr-default")
    use_case = ImportCandidates(OpenpyxlExcelReader(), uow)
    workbook_bytes = _make_workbook_bytes()

    with pytest.raises(InvalidMappingError):
        use_case.execute(
            context,
            job_id=uuid4(),
            workbook_bytes=workbook_bytes,
            sheet_name="Candidates",
            header_row_index=1,
            confirmed_mapping={ColumnField.NAME: "Candidate Name"},
        )

    with pytest.raises(JobNotFoundError):
        use_case.execute(
            context,
            job_id=uuid4(),
            workbook_bytes=workbook_bytes,
            sheet_name="Candidates",
            header_row_index=1,
            confirmed_mapping={ColumnField.RESUME_URL: "Portfolio PDF"},
        )


def test_export_results_writes_status_score_missing_and_reason() -> None:
    uow = _FakeUnitOfWork()
    job_id = uuid4()
    context = TenantContext(tenant_id="zemonk", user_id="hr-default")
    uow.jobs.add(JobTemplate(id=job_id, tenant_id="zemonk", title="SDE Intern"))
    uow.screening_results.records[("zemonk", job_id)] = (
        CandidateExportRecord(
            candidate_id=uuid4(),
            excel_row_number=2,
            status=ScreeningStatus.NEEDS_REVIEW,
            score=None,
            missing_skills=("Git",),
            reason="File unreadable",
        ),
    )

    use_case = ExportResults(OpenpyxlExcelWriter(), uow)
    exported = use_case.execute(
        context,
        job_id=job_id,
        workbook_bytes=_make_workbook_bytes(),
        sheet_name="Candidates",
        header_row_index=1,
    )

    wb = openpyxl.load_workbook(BytesIO(exported))
    try:
        ws = wb["Candidates"]
        assert ws.cell(row=1, column=4).value == "Status"
        assert ws.cell(row=2, column=4).value == "Needs review"
        assert ws.cell(row=2, column=5).value is None
        assert ws.cell(row=2, column=6).value == "Git"
        assert ws.cell(row=2, column=7).value == "File unreadable"
    finally:
        wb.close()
