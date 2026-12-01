from django.core.management.base import BaseCommand, CommandError

from apps.projects.infrastructure.django.models import Project
from apps.search.domain.exceptions import SearchUnavailableError
from apps.search.infrastructure.elasticsearch.indices import ensure_indices
from apps.search.infrastructure.elasticsearch.adapters import (
    ElasticsearchProjectSearch,
    ElasticsearchUserSearch,
)
from apps.users.infrastructure.django.models import User


class Command(BaseCommand):
    help = (
        "Remove Elasticsearch project/user documents that no longer have an "
        "eligible source record. Use --dry-run to inspect without deleting."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Report stale document counts without deleting anything.",
        )

    def handle(self, *args, **options):
        dry_run = options["dry_run"]

        # Resolve source-of-truth records in bounded batches supplied by the
        # Elasticsearch adapter. This avoids loading every eligible UUID into
        # application memory on large installations.
        def valid_project_ids(candidate_ids):
            return Project.objects.filter(
                id__in=candidate_ids, status="ready"
            ).values_list("id", flat=True)

        def valid_user_ids(candidate_ids):
            return User.objects.filter(
                id__in=candidate_ids, is_active=True
            ).values_list("id", flat=True)

        try:
            ensure_indices()
            project_search = ElasticsearchProjectSearch()
            user_search = ElasticsearchUserSearch()
            stale_projects = project_search.prune_stale_documents(
                valid_project_ids, dry_run=dry_run
            )
            stale_users = user_search.prune_stale_documents(
                valid_user_ids, dry_run=dry_run
            )
        except SearchUnavailableError as exc:
            raise CommandError(f"Elasticsearch reconciliation failed: {exc}") from exc

        action = "Would remove" if dry_run else "Removed"
        self.stdout.write(
            self.style.SUCCESS(
                f"{action} {stale_projects} stale project documents and "
                f"{stale_users} stale user documents."
            )
        )
