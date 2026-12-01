from unittest.mock import Mock

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.search.domain.exceptions import SearchUnavailableError


@pytest.mark.django_db
def test_reconcile_search_reports_stale_documents_in_dry_run(monkeypatch, capsys):
    from apps.search.management.commands import reconcile_search

    projects = Mock()
    projects.prune_stale_documents.return_value = 3
    users = Mock()
    users.prune_stale_documents.return_value = 2

    monkeypatch.setattr(reconcile_search, "ensure_indices", lambda: None)
    monkeypatch.setattr(reconcile_search, "ElasticsearchProjectSearch", lambda: projects)
    monkeypatch.setattr(reconcile_search, "ElasticsearchUserSearch", lambda: users)

    call_command("reconcile_search", "--dry-run")

    projects.prune_stale_documents.assert_called_once()
    users.prune_stale_documents.assert_called_once()
    assert projects.prune_stale_documents.call_args.kwargs["dry_run"] is True
    assert users.prune_stale_documents.call_args.kwargs["dry_run"] is True
    assert "Would remove 3 stale project documents and 2 stale user documents." in capsys.readouterr().out


@pytest.mark.django_db
def test_reconcile_search_fails_with_actionable_error(monkeypatch):
    from apps.search.management.commands import reconcile_search

    projects = Mock()
    projects.prune_stale_documents.side_effect = SearchUnavailableError("unavailable")
    monkeypatch.setattr(reconcile_search, "ensure_indices", lambda: None)
    monkeypatch.setattr(reconcile_search, "ElasticsearchProjectSearch", lambda: projects)

    with pytest.raises(CommandError, match="Elasticsearch reconciliation failed"):
        call_command("reconcile_search")
