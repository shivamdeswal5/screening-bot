"""FastAPI router exports."""

from resume_screening.interfaces.api.routers.candidates import (
    router as candidates_router,
)
from resume_screening.interfaces.api.routers.column_mappings import (
    router as column_mappings_router,
)
from resume_screening.interfaces.api.routers.health import (
    router as health_router,
)
from resume_screening.interfaces.api.routers.jobs import router as jobs_router
from resume_screening.interfaces.api.routers.retention import (
    router as retention_router,
)
from resume_screening.interfaces.api.routers.runs import router as runs_router

__all__ = [
    "candidates_router",
    "column_mappings_router",
    "health_router",
    "jobs_router",
    "retention_router",
    "runs_router",
]
