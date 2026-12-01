from __future__ import annotations

from collections.abc import Callable, Iterable

from elasticsearch.helpers import bulk, scan

from elasticsearch.exceptions import ConnectionError as ESConnectionError
from elasticsearch.exceptions import ConnectionTimeout, TransportError

from apps.search.domain.entities import (
    ProjectDocument,
    ProjectSearchResult,
    UserDocument,
    UserSearchResult,
)
from apps.search.domain.exceptions import SearchUnavailableError
from apps.search.domain.ports import ProjectSearchPort, UserSearchPort
from apps.search.infrastructure.elasticsearch.client import get_es_client
from apps.search.infrastructure.elasticsearch.indices import PROJECTS_INDEX, USERS_INDEX

_ES_ERRORS = (ESConnectionError, ConnectionTimeout, TransportError)


def _prune_index_documents(
    es,
    index: str,
    valid_ids_for_batch: Callable[[list[str]], Iterable[str]],
    *,
    dry_run: bool,
    batch_size: int = 500,
) -> int:
    """Prune stale IDs in bounded batches without materializing the full index."""
    stale_count = 0
    batch: list[str] = []

    def flush(candidate_ids: list[str]) -> int:
        valid_ids = {str(value) for value in valid_ids_for_batch(candidate_ids)}
        stale_ids = [doc_id for doc_id in candidate_ids if doc_id not in valid_ids]
        if not dry_run and stale_ids:
            actions = (
                {"_op_type": "delete", "_index": index, "_id": doc_id}
                for doc_id in stale_ids
            )
            _, errors = bulk(
                es,
                actions,
                chunk_size=batch_size,
                raise_on_error=False,
            )
            failed = [
                item
                for item in errors
                if next(iter(item.values()), {}).get("status") != 404
            ]
            if failed:
                raise SearchUnavailableError(
                    f"Failed to delete {len(failed)} stale documents from {index}"
                )
        return len(stale_ids)

    for hit in scan(
        es,
        index=index,
        query={"query": {"match_all": {}}},
        _source=False,
        size=batch_size,
    ):
        batch.append(str(hit["_id"]))
        if len(batch) == batch_size:
            stale_count += flush(batch)
            batch = []

    if batch:
        stale_count += flush(batch)

    return stale_count


class ElasticsearchProjectSearch(ProjectSearchPort):
    def index_project(self, document: ProjectDocument) -> None:
        es = get_es_client()
        try:
            es.index(
                index=PROJECTS_INDEX,
                id=str(document.id),
                body={
                    "title": document.title,
                    "description": document.description,
                    "tags": document.tags,
                    "owner_id": str(document.owner_id) if document.owner_id else None,
                    "owner_username": document.owner_username,
                    "status": document.status,
                },
            )
        except _ES_ERRORS as exc:
            raise SearchUnavailableError("Search index is unreachable") from exc

    def prune_stale_documents(
        self,
        valid_ids_for_batch: Callable[[list[str]], Iterable[str]],
        dry_run: bool = False,
    ) -> int:
        """Remove indexed project documents absent from the source database."""
        es = get_es_client()
        try:
            return _prune_index_documents(
                es, PROJECTS_INDEX, valid_ids_for_batch, dry_run=dry_run
            )
        except _ES_ERRORS as exc:
            raise SearchUnavailableError("Search index is unreachable") from exc

    def delete_project(self, project_id) -> None:
        es = get_es_client()
        try:
            es.delete(index=PROJECTS_INDEX, id=str(project_id), ignore=[404])
        except _ES_ERRORS as exc:
            raise SearchUnavailableError("Search index is unreachable") from exc

    def search_projects(self, query: str, limit: int = 20) -> list[ProjectSearchResult]:
        es = get_es_client()
        try:
            response = es.search(
                index=PROJECTS_INDEX,
                body={
                    "size": limit,
                    "query": {
                        "bool": {
                            "must": {
                                "multi_match": {
                                    "query": query,
                                    "fields": ["title^3", "description", "tags^2"],
                                    "fuzziness": "AUTO",
                                }
                            },
                            # Only surface projects that finished processing -
                            # a "pending"/"rejected" upload shouldn't show up
                            # in someone else's search results.
                            "filter": {"term": {"status": "ready"}},
                        }
                    },
                },
            )
        except _ES_ERRORS as exc:
            raise SearchUnavailableError("Search index is unreachable") from exc

        return [
            ProjectSearchResult(
                id=hit["_id"],
                title=hit["_source"]["title"],
                description=hit["_source"]["description"],
                tags=hit["_source"].get("tags", []),
                owner_username=hit["_source"].get("owner_username", ""),
                score=hit["_score"],
            )
            for hit in response["hits"]["hits"]
        ]


class ElasticsearchUserSearch(UserSearchPort):
    def index_user(self, document: UserDocument) -> None:
        es = get_es_client()
        try:
            es.index(
                index=USERS_INDEX,
                id=str(document.id),
                body={"username": document.username, "bio": document.bio},
            )
        except _ES_ERRORS as exc:
            raise SearchUnavailableError("Search index is unreachable") from exc

    def prune_stale_documents(
        self,
        valid_ids_for_batch: Callable[[list[str]], Iterable[str]],
        dry_run: bool = False,
    ) -> int:
        """Remove indexed user documents absent from the source database."""
        es = get_es_client()
        try:
            return _prune_index_documents(
                es, USERS_INDEX, valid_ids_for_batch, dry_run=dry_run
            )
        except _ES_ERRORS as exc:
            raise SearchUnavailableError("Search index is unreachable") from exc

    def delete_user(self, user_id) -> None:
        es = get_es_client()
        try:
            es.delete(index=USERS_INDEX, id=str(user_id), ignore=[404])
        except _ES_ERRORS as exc:
            raise SearchUnavailableError("Search index is unreachable") from exc

    def search_users(self, query: str, limit: int = 20) -> list[UserSearchResult]:
        es = get_es_client()
        try:
            response = es.search(
                index=USERS_INDEX,
                body={
                    "size": limit,
                    "query": {
                        "multi_match": {
                            "query": query,
                            "fields": ["username^2", "bio"],
                            "fuzziness": "AUTO",
                        }
                    },
                },
            )
        except _ES_ERRORS as exc:
            raise SearchUnavailableError("Search index is unreachable") from exc

        return [
            UserSearchResult(
                id=hit["_id"],
                username=hit["_source"]["username"],
                bio=hit["_source"].get("bio", ""),
                score=hit["_score"],
            )
            for hit in response["hits"]["hits"]
        ]
