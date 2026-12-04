"""End-to-end API integration tests for M7 against live Postgres."""

import json
import os
from io import BytesIO
from pathlib import Path
from uuid import UUID, uuid4

import openpyxl
import pytest
from fastapi.testclient import TestClient

from resume_screening.config.settings import Settings
from resume_screening.domain.entities import (
    ScreeningOutcomeRecord,
    ScreeningStatus,
)
from resume_screening.infrastructure.db.models import (
    ColumnMappingModel,
    JobModel,
)
from resume_screening.infrastructure.db.session import (
    create_db_engine,
    create_session_factory,
)
from resume_screening.infrastructure.db.unit_of_work import SqlAlchemyUnitOfWork
from resume_screening.infrastructure.storage import LocalFileStorage
from resume_screening.interfaces.api.dependencies import (
    get_file_storage,
    get_task_dispatcher,
)
from resume_screening.main import create_app


def _live_settings(storage_dir: Path, tenant_id: str) -> Settings:
    database_url = os.environ.get("DATABASE_URL")
    redis_url = os.environ.get("REDIS_URL")
    if not database_url or not redis_url:
        pytest.skip("DATABASE_URL and REDIS_URL required for integration tests")
    return Settings(
        _env_file=None,
        database_url=database_url,
        redis_url=redis_url,
        default_tenant_id=tenant_id,
        default_user_id="hr-integration",
        storage_dir=str(storage_dir),
    )


class _SpyDispatcher:
    def __init__(self) -> None:
        self.dispatched: list[tuple[str, UUID, tuple[UUID, ...]]] = []

    def dispatch_candidate_screening(
        self,
        *,
        tenant_id: str,
        batch_run_id: UUID,
        candidate_ids: object,
    ) -> None:
        self.dispatched.append(
            (tenant_id, batch_run_id, tuple(candidate_ids))  # type: ignore[arg-type]
        )


def _build_sample_excel() -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Candidates"
    ws.append(["Full Name", "Email ID", "Mobile No.", "Google Drive Link"])
    ws.append(
        [
            "Ananya Fake",
            "ananya.fake@example.org",
            "9876543210",
            "https://drive.google.com/file/d/fake_api_1/view",
        ]
    )
    ws.append(
        [
            "Rohan Fake",
            "rohan.fake@example.org",
            "9876543211",
            "https://drive.google.com/file/d/fake_api_2/view",
        ]
    )
    buf = BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()


@pytest.mark.integration
def test_m7_full_api_lifecycle_and_openapi(tmp_path: Path) -> None:
    tenant_id = f"test-m7-{uuid4().hex[:8]}"
    settings = _live_settings(tmp_path, tenant_id)
    app = create_app(settings)
    storage = LocalFileStorage(tmp_path)
    dispatcher = _SpyDispatcher()
    app.dependency_overrides[get_file_storage] = lambda: storage
    app.dependency_overrides[get_task_dispatcher] = lambda: dispatcher

    engine = create_db_engine(settings.database_url)
    session_factory = create_session_factory(engine)
    uow = SqlAlchemyUnitOfWork(session_factory)
    excel_bytes = _build_sample_excel()

    try:
        with TestClient(app) as client:
            openapi = client.get("/openapi.json")
            assert openapi.status_code == 200
            paths = openapi.json()["paths"]
            assert "/jobs" in paths
            assert "/jobs/{job_id}/results" in paths
            assert "/candidates/{candidate_id}/override" in paths

            create_resp = client.post(
                "/jobs",
                json={
                    "title": "Backend Engineer Intern",
                    "mustHaveCompetencies": ["Python", "Git"],
                    "niceToHaveCompetencies": ["FastAPI"],
                },
            )
            assert create_resp.status_code == 201
            job = create_resp.json()
            job_id = job["id"]
            assert job["hasSourceExcel"] is False

            patch_resp = client.patch(
                f"/jobs/{job_id}",
                json={"title": "Backend SDE Intern"},
            )
            assert patch_resp.status_code == 200
            assert patch_resp.json()["title"] == "Backend SDE Intern"

            preview_resp = client.post(
                f"/jobs/{job_id}/preview-mapping",
                files={
                    "file": (
                        "campus.xlsx",
                        excel_bytes,
                        "application/octet-stream",
                    )
                },
            )
            assert preview_resp.status_code == 200
            preview_data = preview_resp.json()
            assert preview_data["selectedSheet"] == "Candidates"
            assert preview_data["missingRequired"] == []

            import_resp = client.post(
                f"/jobs/{job_id}/import",
                files={
                    "file": (
                        "campus.xlsx",
                        excel_bytes,
                        "application/octet-stream",
                    )
                },
                data={
                    "sheet_name": "Candidates",
                    "header_row_index": "1",
                    "mapping_json": json.dumps(
                        preview_data["suggestedMapping"]
                    ),
                    "save_mapping": "true",
                    "mapping_name": "M7 Campus Layout",
                },
            )
            assert import_resp.status_code == 201
            assert import_resp.json()["importedCount"] == 2
            stored = storage.get_bytes(f"{tenant_id}/{job_id}/source.xlsx")
            assert stored == excel_bytes

            mappings_resp = client.get("/column-mappings")
            assert mappings_resp.status_code == 200
            assert any(
                m["name"] == "M7 Campus Layout" for m in mappings_resp.json()
            )

            run_resp = client.post(f"/jobs/{job_id}/runs")
            assert run_resp.status_code == 202
            run_data = run_resp.json()
            run_id = run_data["id"]
            assert run_data["totalCandidates"] == 2
            assert len(dispatcher.dispatched) == 1

            status_resp = client.get(f"/runs/{run_id}")
            assert status_resp.status_code == 200
            assert status_resp.json()["id"] == run_id

            with uow as tx:
                cands = tx.candidates.list_by_job(tenant_id, UUID(job_id))
                tx.screening_results.upsert_result(
                    ScreeningOutcomeRecord(
                        candidate_id=cands[0].id,
                        tenant_id=tenant_id,
                        status=ScreeningStatus.RECOMMENDED,
                        score=89,
                        reason="Strong FastAPI APIs",
                        missing_skills=(),
                        model_name="gemini-2.5-flash",
                        prompt_version="v1",
                    )
                )
                tx.screening_results.upsert_result(
                    ScreeningOutcomeRecord(
                        candidate_id=cands[1].id,
                        tenant_id=tenant_id,
                        status=ScreeningStatus.REJECTED,
                        failed_rule="must_have_skills",
                        reason="Missing must-have skill: Git",
                        missing_skills=("Git",),
                    )
                )
                tx.commit()

            results_resp = client.get(f"/jobs/{job_id}/results")
            assert results_resp.status_code == 200
            results = results_resp.json()
            assert len(results) == 2
            assert results[0]["score"] == 89

            filtered_resp = client.get(
                f"/jobs/{job_id}/results",
                params={
                    "status": "recommended",
                    "minScore": 80,
                    "search": "Ananya",
                },
            )
            assert filtered_resp.status_code == 200
            assert len(filtered_resp.json()) == 1

            second_cand_id = str(cands[1].id)
            override_resp = client.post(
                f"/candidates/{second_cand_id}/override",
                json={
                    "newStatus": "needs_review",
                    "note": "Recruiter wants manual portfolio review",
                },
            )
            assert override_resp.status_code == 201
            assert override_resp.json()["oldStatus"] == "rejected"
            assert override_resp.json()["newStatus"] == "needs_review"

            history_resp = client.get(f"/candidates/{second_cand_id}/overrides")
            assert history_resp.status_code == 200
            assert len(history_resp.json()) == 1

            export_resp = client.get(f"/jobs/{job_id}/export")
            assert export_resp.status_code == 200
            wb = openpyxl.load_workbook(BytesIO(export_resp.content))
            try:
                ws = wb["Candidates"]
                assert ws.cell(row=2, column=5).value == "Recommended"
                assert ws.cell(row=2, column=6).value == 89
                assert ws.cell(row=3, column=5).value == "Needs review"
            finally:
                wb.close()

            del_resp = client.delete(f"/jobs/{job_id}")
            assert del_resp.status_code == 204
            assert client.get(f"/jobs/{job_id}").status_code == 404

            purge_resp = client.post(
                "/retention/purge",
                params={"retentionDays": 90},
            )
            assert purge_resp.status_code == 200
            assert purge_resp.json()["deletedJobsCount"] == 0
    finally:
        with session_factory() as session:
            session.query(ColumnMappingModel).filter_by(
                tenant_id=tenant_id
            ).delete()
            session.query(JobModel).filter_by(tenant_id=tenant_id).delete()
            session.commit()
        engine.dispose()
