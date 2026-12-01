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

        # Build source-of-truth ID sets. UUIDs are stringified to match the
        # IDs used by the Elasticsearch adapters.
        valid_project_ids = {
            str(value)
            for value in Project.objects.filter(status="ready").values_list("id", flat=True).iterator()
        }
        valid_user_ids = {
            str(value)
            for value in User.objects.filter(is_active=True).values_list("id", flat=True).iterator()
        }

        try:
            ensure_indices()
        except SearchUnavailableError as exc:
            raise CommandError(f"Elasticsearch reconciliation failed: {exc}") from exc

        project_search = ElasticsearchProjectSearch()
        user_search = ElasticsearchUserSearch()

        try:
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
