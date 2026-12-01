import logging

from celery import shared_task
from celery.exceptions import Retry

from apps.search.domain.entities import ProjectDocument, UserDocument
from apps.search.domain.exceptions import SearchUnavailableError
from apps.search.application.services import IndexProjectService, IndexUserService
from apps.search.infrastructure.elasticsearch.adapters import (
    ElasticsearchProjectSearch,
    ElasticsearchUserSearch,
)
from apps.search.infrastructure.elasticsearch.indices import ensure_indices

logger = logging.getLogger(__name__)


def _retry_or_give_up(task, exc: SearchUnavailableError) -> None:
    """
    Preserve Celery's Retry control-flow exception so the worker can
    reschedule the task. Only swallow the original search outage once
    Celery has exhausted its configured retries; a broad Exception
    handler here would silently disable retries.
    """
    try:
        task.retry(exc=exc)
    except Retry:
        raise
    except SearchUnavailableError:
        logger.error(
            "Search indexing abandoned after retries were exhausted: %s",
            exc,
        )


@shared_task(bind=True, max_retries=5, default_retry_delay=15)
def index_project_task(self, project_id):
    from apps.projects.infrastructure.django.models import Project

    project = Project.objects.filter(id=project_id).select_related("owner").first()
    if not project or project.status != "ready":
        return

    document = ProjectDocument(
        id=project.id,
        title=project.title,
        description=project.description,
        tags=list(project.tags.values_list("name", flat=True)),
        owner_id=project.owner_id,
        owner_username=project.owner.username,
        status=project.status,
    )

    try:
        ensure_indices()
        IndexProjectService(repository=ElasticsearchProjectSearch()).index(document)
    except SearchUnavailableError as exc:
        _retry_or_give_up(self, exc)


@shared_task(bind=True, max_retries=5, default_retry_delay=15)
def index_user_task(self, user_id):
    from apps.users.infrastructure.django.models import User

    user = User.objects.filter(id=user_id, is_active=True).first()
    if not user:
        return

    document = UserDocument(id=user.id, username=user.username, bio=user.bio)

    try:
        ensure_indices()
        IndexUserService(repository=ElasticsearchUserSearch()).index(document)
    except SearchUnavailableError as exc:
        _retry_or_give_up(self, exc)


@shared_task(bind=True, max_retries=5, default_retry_delay=15)
def delete_project_document_task(self, project_id):
    try:
        ElasticsearchProjectSearch().delete_project(project_id)
    except SearchUnavailableError as exc:
        _retry_or_give_up(self, exc)


@shared_task(bind=True, max_retries=5, default_retry_delay=15)
def delete_user_document_task(self, user_id):
    try:
        ElasticsearchUserSearch().delete_user(user_id)
    except SearchUnavailableError as exc:
        _retry_or_give_up(self, exc)
