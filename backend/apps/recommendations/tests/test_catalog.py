import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test.utils import CaptureQueriesContext
from django.db import connection

from apps.projects.infrastructure.django.models import Project, Tag
from apps.recommendations.infrastructure.django.catalog import DjangoProjectCatalog


@pytest.mark.django_db
def test_list_ready_projects_uses_prefetched_tags():
    user = get_user_model().objects.create_user(
        email="catalog@example.com",
        username="catalog-user",
        password="S3curePass!23",
    )
    tag = Tag.objects.create(name="django")
    for index in range(3):
        project = Project.objects.create(
            owner=user,
            title=f"Project {index}",
            description="A test project",
            file=SimpleUploadedFile(f"{index}.pdf", b"%PDF-1.4 test"),
            file_size=13,
            content_type="application/pdf",
            status="ready",
        )
        project.tags.add(tag)

    with CaptureQueriesContext(connection) as queries:
        projects = DjangoProjectCatalog().list_ready_projects()

    # One query for projects + joined owner, and one prefetch query for tags.
    # This remains constant as the number of projects grows.
    assert len(queries) == 2
    assert len(projects) == 3
    assert all(project["tags"] == ["django"] for project in projects)
