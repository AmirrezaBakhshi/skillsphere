from apps.projects.infrastructure.django.models import Project
from apps.recommendations.domain.ports import ProjectCatalogPort


class DjangoProjectCatalog(ProjectCatalogPort):
    def list_ready_projects(self) -> list[dict]:
        projects = (
            Project.objects.filter(status="ready")
            .select_related("owner")
            .prefetch_related("tags")
        )
        return [
            {
                "id": project.id,
                "title": project.title,
                "description": project.description,
                "owner_id": project.owner_id,
                "owner_username": project.owner.username,
                # Use the prefetched related manager's cache. Calling
                # values_list() here would issue a new query per project
                # and defeat prefetch_related("tags").
                "tags": [tag.name for tag in project.tags.all()],
                "download_count": project.download_count,
            }
            for project in projects
        ]
