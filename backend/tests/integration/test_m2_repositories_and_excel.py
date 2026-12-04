"""Integration tests for M2 repositories, UnitOfWork, and column_mappings."""

import os
from io import BytesIO
from uuid import uuid4

import openpyxl
import pytest
from sqlalchemy import inspect

from resume_screening.application.use_cases import (
    ExportResults,
    ImportCandidates,
    PreviewExcelMapping,
)
from resume_screening.domain.column_mapping import ColumnField
from resume_screening.domain.entities import JobTemplate, TenantContext
from resume_screening.infrastructure.db.models import (
    CandidateModel,
    ColumnMappingModel,
    JobModel,
    ScreeningResultModel,
)
from resume_screening.infrastructure.db.session import (
    create_db_engine,
    create_session_factory,
)
from resume_screening.infrastructure.db.unit_of_work import SqlAlchemyUnitOfWork
from resume_screening.infrastructure.excel import (
    OpenpyxlExcelReader,
    OpenpyxlExcelWriter,
)


def _live_database_url() -> str:
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        pytest.skip("DATABASE_URL required for integration tests")
    return database_url


def _sample_sheet_bytes() -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Drive Sheet"
    ws.append(["Full Name", "Email", "Phone", "Drive Link"])
    ws.append(
        [
            "Riya Test",
            "riya.test@example.org",
            "9988776655",
            "https://drive.google.com/file/d/fake_int_1/view",
        ]
    )
    buf = BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()


@pytest.mark.integration
def test_column_mappings_table_exists_with_tenant_columns() -> None:
    engine = create_db_engine(_live_database_url())
    try:
        inspector = inspect(engine)
        assert "column_mappings" in set(inspector.get_table_names())
        cols = {c["name"] for c in inspector.get_columns("column_mappings")}
        assert {"tenant_id", "created_at", "updated_at"}.issubset(cols)
    finally:
        engine.dispose()


@pytest.mark.integration
def test_m2_import_preview_and_export_roundtrip_with_postgres() -> None:
    engine = create_db_engine(_live_database_url())
    session_factory = create_session_factory(engine)
    uow = SqlAlchemyUnitOfWork(session_factory)
    tenant_id = f"test-tenant-{uuid4().hex[:8]}"
    context = TenantContext(tenant_id=tenant_id, user_id="hr-test")
    job_id = uuid4()
    workbook_bytes = _sample_sheet_bytes()

    try:
        with uow as tx:
            tx.jobs.add(
                JobTemplate(
                    id=job_id,
                    tenant_id=tenant_id,
                    title="Integration SDE",
                )
            )
            tx.commit()

        import_uc = ImportCandidates(OpenpyxlExcelReader(), uow)
        import_res = import_uc.execute(
            context,
            job_id=job_id,
            workbook_bytes=workbook_bytes,
            sheet_name="Drive Sheet",
            header_row_index=1,
            confirmed_mapping={
                ColumnField.NAME: "Full Name",
                ColumnField.EMAIL: "Email",
                ColumnField.PHONE: "Phone",
                ColumnField.RESUME_URL: "Drive Link",
            },
            save_mapping=True,
            mapping_name="Integration Template",
        )
        assert import_res.imported_count == 1

        preview_uc = PreviewExcelMapping(OpenpyxlExcelReader(), uow)
        preview_res = preview_uc.execute(context, workbook_bytes)
        assert preview_res.saved_mapping_applied is True
        assert preview_res.saved_mapping_name == "Integration Template"

        with session_factory() as session:
            cand = (
                session.query(CandidateModel)
                .filter_by(
                    tenant_id=tenant_id,
                    job_id=job_id,
                )
                .one()
            )
            session.add(
                ScreeningResultModel(
                    tenant_id=tenant_id,
                    candidate_id=cand.id,
                    status="recommended",
                    score=91,
                    reason="Strong projects",
                    missing_skills=[],
                )
            )
            session.commit()

        export_uc = ExportResults(OpenpyxlExcelWriter(), uow)
        exported_bytes = export_uc.execute(
            context,
            job_id=job_id,
            workbook_bytes=workbook_bytes,
            sheet_name="Drive Sheet",
            header_row_index=1,
        )
        wb = openpyxl.load_workbook(BytesIO(exported_bytes))
        try:
            ws = wb["Drive Sheet"]
            assert ws.cell(row=2, column=5).value == "Recommended"
            assert ws.cell(row=2, column=6).value == 91
        finally:
            wb.close()
    finally:
        with session_factory() as session:
            session.query(ColumnMappingModel).filter_by(
                tenant_id=tenant_id
            ).delete()
            session.query(JobModel).filter_by(tenant_id=tenant_id).delete()
            session.commit()
        engine.dispose()
