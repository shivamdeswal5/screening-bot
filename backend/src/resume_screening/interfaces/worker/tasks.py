"""Background Celery task definitions and worker runtime wiring."""

from functools import lru_cache
from uuid import UUID

import structlog
from redis import Redis

from resume_screening.application.ports import LlmClient
from resume_screening.application.use_cases import (
    FetchAndParseResume,
    ScreenCandidate,
)
from resume_screening.config.settings import get_settings
from resume_screening.domain.entities.tenant_context import TenantContext
from resume_screening.infrastructure.cache import RedisTtlCache
from resume_screening.infrastructure.db.session import (
    create_db_engine,
    create_session_factory,
)
from resume_screening.infrastructure.db.unit_of_work import SqlAlchemyUnitOfWork
from resume_screening.infrastructure.fetchers import (
    DRIVE_ALLOWED_HOSTS,
    DRIVE_ALLOWED_SUFFIXES,
    GoogleDriveFetcher,
    HttpProjectLinkChecker,
    SafeHttpClient,
)
from resume_screening.infrastructure.github import (
    GITHUB_ALLOWED_HOSTS,
    GithubApiClient,
)
from resume_screening.infrastructure.llm import (
    GeminiClient,
    GuardedLlmClient,
)
from resume_screening.infrastructure.parsing import CompositeResumeParser
from resume_screening.interfaces.worker.celery_app import celery_app

logger = structlog.get_logger(__name__)


@lru_cache(maxsize=1)
def _get_screen_candidate_use_case() -> ScreenCandidate:
    """Build and cache worker dependencies per worker process."""
    settings = get_settings()
    engine = create_db_engine(settings.database_url)
    session_factory = create_session_factory(engine)
    uow = SqlAlchemyUnitOfWork(session_factory)
    redis_client = Redis.from_url(settings.redis_url, decode_responses=True)
    ttl_cache = RedisTtlCache(redis_client)

    drive_http = SafeHttpClient(
        allowed_hosts=DRIVE_ALLOWED_HOSTS,
        allowed_host_suffixes=DRIVE_ALLOWED_SUFFIXES,
        timeout_seconds=settings.resume_fetch_timeout_seconds,
        max_bytes=settings.resume_max_bytes,
    )
    fetcher = GoogleDriveFetcher(
        api_key=settings.google_drive_api_key,
        http_client=drive_http,
        max_bytes=settings.resume_max_bytes,
    )
    parser = CompositeResumeParser()
    fetch_and_parse = FetchAndParseResume(fetcher, parser, uow)

    link_http = SafeHttpClient(
        allowed_hosts=None,
        allowed_schemes=frozenset({"http", "https"}),
        timeout_seconds=settings.project_link_timeout_seconds,
        max_attempts=2,
    )
    link_checker = HttpProjectLinkChecker(
        http_client=link_http,
        cache=ttl_cache,
        cache_ttl_seconds=settings.link_cache_ttl_seconds,
    )

    github_http = SafeHttpClient(
        allowed_hosts=GITHUB_ALLOWED_HOSTS,
        timeout_seconds=settings.github_timeout_seconds,
    )
    github_client = GithubApiClient(
        http_client=github_http,
        github_token=settings.github_token,
        cache=ttl_cache,
        cache_ttl_seconds=settings.github_cache_ttl_seconds,
    )

    llm_client: LlmClient | None = None
    if settings.gemini_api_key and settings.gemini_api_key.strip():
        gemini = GeminiClient(
            api_key=settings.gemini_api_key,
            model_name=settings.gemini_model,
            prompt_version=settings.llm_prompt_version,
            timeout_seconds=settings.llm_timeout_seconds,
        )
        llm_client = GuardedLlmClient(
            gemini,
            cache=ttl_cache,
            cache_ttl_seconds=settings.llm_cache_ttl_seconds,
        )

    return ScreenCandidate(
        uow=uow,
        fetch_and_parse=fetch_and_parse,
        link_checker=link_checker,
        github_client=github_client,
        llm_client=llm_client,
    )


@celery_app.task(name="resume_screening.ping")
def ping() -> str:
    """Simple task verifying worker execution."""
    logger.info("worker_ping_executed")
    return "pong"


@celery_app.task(name="resume_screening.screen_candidate")
def screen_candidate(
    *,
    tenant_id: str,
    batch_run_id: str,
    candidate_id: str,
) -> str:
    """Screen a single candidate inside an isolated Celery task."""
    settings = get_settings()
    context = TenantContext(
        tenant_id=tenant_id,
        user_id=settings.default_user_id,
    )
    use_case = _get_screen_candidate_use_case()
    outcome = use_case.execute(
        context,
        candidate_id=UUID(candidate_id),
        batch_run_id=UUID(batch_run_id),
    )
    return outcome.status.value
