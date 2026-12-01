from __future__ import annotations

from typing import BinaryIO
from uuid import UUID

from apps.projects.domain.entities import ProjectEntity
from apps.projects.domain.ports import ProjectRepository
from apps.projects.infrastructure.django.models import Project, Tag


class DjangoProjectRepository(ProjectRepository):
    def create(
        self,
        *,
        owner_id: UUID,
        title: str,
        description: str,
        file: BinaryIO,
        file_name: str,
        file_size: int,
        content_type: str,
        tags: list[str] = (),
    ) -> ProjectEntity:
        project = Project(
            owner_id=owner_id,
            title=title,
            description=description,
            file_size=file_size,
            content_type=content_type,
            status="pending",
        )
        project.file.save(file_name, file, save=True)

        if tags:
            tag_objects = [
                Tag.objects.get_or_create(name=name.strip().lower())[0]
                for name in tags
                if name.strip()
            ]
            project.tags.set(tag_objects)

        return self._to_entity(project)

    def get_for_owner(self, *, project_id: UUID, owner_id: UUID) -> ProjectEntity | None:
        project = Project.objects.filter(id=project_id, owner_id=owner_id).first()
        return self._to_entity(project) if project else None

    def open_file_for_owner(self, *, project_id: UUID, owner_id: UUID):
        project = Project.objects.filter(
            id=project_id, owner_id=owner_id, status="ready"
        ).first()
        if not project or not project.file:
            return None
        return project.file.open("rb")

    def list_for_owner(self, owner_id: UUID) -> list[ProjectEntity]:
        return [self._to_entity(p) for p in Project.objects.filter(owner_id=owner_id)]

    def set_status(self, *, project_id: UUID, status: str) -> None:
        Project.objects.filter(id=project_id).update(status=status)

    @staticmethod
    def _to_entity(project: Project) -> ProjectEntity:
        return ProjectEntity(
            id=project.id,
            owner_id=project.owner_id,
            title=project.title,
            description=project.description,
            file_name=project.file.name.rsplit("/", 1)[-1] if project.file else "",
            file_size=project.file_size,
            content_type=project.content_type,
            status=project.status,
            download_count=project.download_count,
            tags=list(project.tags.values_list("name", flat=True)) if project.pk else [],
            created_at=project.created_at,
        )
