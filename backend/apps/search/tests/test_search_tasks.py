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
