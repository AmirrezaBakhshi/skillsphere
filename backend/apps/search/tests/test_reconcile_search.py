from unittest.mock import Mock

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.search.domain.exceptions import SearchUnavailableError
from apps.search.infrastructure.elasticsearch import adapters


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
    assert callable(projects.prune_stale_documents.call_args.args[0])
    assert callable(users.prune_stale_documents.call_args.args[0])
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


def test_prune_index_documents_uses_bounded_batches_and_deletes_only_stale_ids(monkeypatch):
    es = Mock()
    hits = [{"_id": f"doc-{index}"} for index in range(5)]
    monkeypatch.setattr(adapters, "scan", lambda *args, **kwargs: iter(hits))
    bulk_call = Mock(return_value=(2, []))
    monkeypatch.setattr(adapters, "bulk", bulk_call)
    batches = []

    def valid_ids(candidate_ids):
        batches.append(list(candidate_ids))
        return {doc_id for doc_id in candidate_ids if doc_id in {"doc-1", "doc-3"}}

    removed = adapters._prune_index_documents(
        es, "test-index", valid_ids, dry_run=False, batch_size=2
    )

    assert removed == 3
    assert batches == [["doc-0", "doc-1"], ["doc-2", "doc-3"], ["doc-4"]]
    assert bulk_call.call_count == 3
    first_actions = list(bulk_call.call_args_list[0].args[1])
    assert [action["_id"] for action in first_actions] == ["doc-0"]


def test_prune_index_documents_dry_run_never_deletes(monkeypatch):
    es = Mock()
    monkeypatch.setattr(
        adapters, "scan", lambda *args, **kwargs: iter([{"_id": "stale"}, {"_id": "valid"}])
    )
    bulk_call = Mock()
    monkeypatch.setattr(adapters, "bulk", bulk_call)

    removed = adapters._prune_index_documents(
        es, "test-index", lambda ids: {"valid"}, dry_run=True, batch_size=10
    )

    assert removed == 1
    bulk_call.assert_not_called()


def test_prune_index_documents_ignores_already_missing_documents(monkeypatch):
    es = Mock()
    monkeypatch.setattr(adapters, "scan", lambda *args, **kwargs: iter([{"_id": "stale"}]))
    monkeypatch.setattr(
        adapters,
        "bulk",
        lambda *args, **kwargs: (0, [{"delete": {"status": 404, "result": "not_found"}}]),
    )

    removed = adapters._prune_index_documents(
        es, "test-index", lambda ids: set(), dry_run=False, batch_size=10
    )

    assert removed == 1
