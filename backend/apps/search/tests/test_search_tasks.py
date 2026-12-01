from unittest.mock import Mock

import pytest
from celery.exceptions import Retry

from apps.search.domain.exceptions import SearchUnavailableError
from apps.search.tasks import _retry_or_give_up


def test_indexing_task_preserves_celery_retry_signal():
    task = Mock()
    retry_signal = Retry("retry scheduled")
    task.retry.side_effect = retry_signal

    with pytest.raises(Retry) as raised:
        _retry_or_give_up(task, SearchUnavailableError("Elasticsearch unavailable"))

    assert raised.value is retry_signal
    task.retry.assert_called_once()


def test_indexing_task_logs_when_retries_are_exhausted(caplog):
    task = Mock()
    task.retry.side_effect = SearchUnavailableError("Elasticsearch unavailable")

    _retry_or_give_up(task, SearchUnavailableError("Elasticsearch unavailable"))

    assert "abandoned after retries were exhausted" in caplog.text
    task.retry.assert_called_once()


def test_delete_project_document_task_uses_idempotent_adapter(monkeypatch):
    from apps.search import tasks

    repository = Mock()
    monkeypatch.setattr(tasks, "ElasticsearchProjectSearch", lambda: repository)

    tasks.delete_project_document_task.run("project-123")

    repository.delete_project.assert_called_once_with("project-123")


def test_delete_user_document_task_uses_idempotent_adapter(monkeypatch):
    from apps.search import tasks

    repository = Mock()
    monkeypatch.setattr(tasks, "ElasticsearchUserSearch", lambda: repository)

    tasks.delete_user_document_task.run("user-123")

    repository.delete_user.assert_called_once_with("user-123")
