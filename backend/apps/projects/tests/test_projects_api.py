import io
import uuid

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_upload_project_succeeds_and_becomes_ready(authed_client):
    file = SimpleUploadedFile("notes.pdf", b"%PDF-1.4 fake pdf content", content_type="application/pdf")

    response = authed_client.post(
        "/api/v1/projects/upload/",
        {"title": "My Notes", "description": "some notes", "file": file},
        format="multipart",
    )

    assert response.status_code == 201
    assert response.data["title"] == "My Notes"
    # The response is built from the entity as of creation time, before the
    # background task runs - so it's correctly "pending" here even though
    # Celery has already finished processing it (eager mode) by now.
    assert response.data["status"] == "pending"

    listing = authed_client.get("/api/v1/projects/mine/")
    assert listing.data[0]["status"] == "ready"


@pytest.mark.django_db
def test_upload_rejects_disallowed_content_type(authed_client):
    file = SimpleUploadedFile("virus.exe", b"MZ...", content_type="application/x-msdownload")

    response = authed_client.post(
        "/api/v1/projects/upload/",
        {"title": "Bad file", "file": file},
        format="multipart",
    )

    assert response.status_code == 422


@pytest.mark.django_db
def test_upload_rejects_oversized_file(authed_client, settings):
    settings.PROJECT_UPLOAD_MAX_SIZE_BYTES = 10
    file = SimpleUploadedFile("big.pdf", b"x" * 100, content_type="application/pdf")

    response = authed_client.post(
        "/api/v1/projects/upload/",
        {"title": "Too big", "file": file},
        format="multipart",
    )

    assert response.status_code == 422


@pytest.mark.django_db
def test_list_mine_only_shows_own_projects(authed_client):
    file = SimpleUploadedFile("a.pdf", b"%PDF-1.4\\n%\\xe2\\xe3\\xcf\\xd3\\n1 0 obj\\n<< /Type /Catalog >>\\nendobj\\n%%EOF", content_type="application/pdf")
    authed_client.post(
        "/api/v1/projects/upload/", {"title": "A", "file": file}, format="multipart"
    )

    response = authed_client.get("/api/v1/projects/mine/")
    assert response.status_code == 200
    assert len(response.data) == 1
    assert response.data[0]["title"] == "A"


@pytest.mark.django_db
def test_download_requires_ownership(authed_client):
    response = authed_client.get(f"/api/v1/projects/{uuid.uuid4()}/download/")
    assert response.status_code == 404


@pytest.mark.django_db
def test_project_download_is_owner_only_and_not_cacheable(authed_client):
    uploaded = SimpleUploadedFile(
        "private-notes.pdf",
        b"%PDF-1.4\\nprivate test document\\n%%EOF",
        content_type="application/pdf",
    )
    upload_response = authed_client.post(
        "/api/v1/projects/upload/",
        {"title": "Private notes", "file": uploaded},
        format="multipart",
    )
    assert upload_response.status_code == 201
    project_id = upload_response.data["id"]

    # A different authenticated account must not be able to download the file.
    outsider = APIClient()
    registration = outsider.post(
        "/api/v1/auth/register/",
        {
            "email": "project-outsider@example.com",
            "username": "project-outsider",
            "password": "S3curePass!23",
        },
        format="json",
    )
    assert registration.status_code == 200
    outsider.credentials(HTTP_AUTHORIZATION=f"Bearer {registration.data['access']}")
    denied = outsider.get(f"/api/v1/projects/{project_id}/download/")
    assert denied.status_code == 404

    # The owner can still download it, but the response must not be cached
    # or interpreted as inline active content by browsers.
    allowed = authed_client.get(f"/api/v1/projects/{project_id}/download/")
    assert allowed.status_code == 200
    assert allowed["Cache-Control"] == "private, no-store"
    assert allowed["X-Content-Type-Options"] == "nosniff"
    assert "attachment" in allowed["Content-Disposition"]
    assert b"private test document" in b"".join(allowed.streaming_content)


@pytest.mark.parametrize(
    ("filename", "content", "content_type"),
    [
        ("fake.pdf", b"MZ\x90\x00not a PDF", "application/pdf"),
        ("fake.png", b"\xff\xd8\xffnot a PNG", "image/png"),
        ("fake.zip", b"not a ZIP archive", "application/zip"),
    ],
)
@pytest.mark.django_db
def test_upload_rejects_content_type_spoofing(authed_client, filename, content, content_type):
    file = SimpleUploadedFile(filename, content, content_type=content_type)

    response = authed_client.post(
        "/api/v1/projects/upload/",
        {"title": "Spoofed upload", "file": file},
        format="multipart",
    )

    assert response.status_code == 422


@pytest.mark.django_db
@pytest.mark.parametrize("project_status", ["pending", "processing", "rejected"])
def test_download_rejects_projects_that_are_not_ready(authed_client, project_status):
    from apps.projects.infrastructure.django.models import Project

    project_file = SimpleUploadedFile(
        "private.pdf", b"%PDF-1.4 test document", content_type="application/pdf"
    )
    project = Project.objects.create(
        owner_id=authed_client.user_id,
        title="Not ready",
        file=project_file,
        file_size=project_file.size,
        content_type="application/pdf",
        status=project_status,
    )

    response = authed_client.get(f"/api/v1/projects/{project.id}/download/")

    assert response.status_code == 409
    project.refresh_from_db()
    assert project.download_count == 0


@pytest.mark.django_db
def test_ready_project_download_uses_storage_and_increments_count(authed_client):
    from apps.projects.infrastructure.django.models import Project

    content = b"%PDF-1.4 ready project content"
    project_file = SimpleUploadedFile(
        "portfolio.pdf", content, content_type="application/pdf"
    )
    project = Project.objects.create(
        owner_id=authed_client.user_id,
        title="Ready project",
        file=project_file,
        file_size=len(content),
        content_type="application/pdf",
        status="ready",
    )

    response = authed_client.get(f"/api/v1/projects/{project.id}/download/")

    assert response.status_code == 200
    assert response["Content-Disposition"] == 'attachment; filename="portfolio.pdf"'
    assert response["Cache-Control"] == "private, no-store"
    assert response["X-Content-Type-Options"] == "nosniff"
    assert b"".join(response.streaming_content) == content
    project.refresh_from_db()
    assert project.download_count == 1


@pytest.mark.django_db(transaction=True)
def test_deleting_project_removes_stored_file_after_commit(tmp_path, settings, django_user_model):
    from pathlib import Path

    from django.core.files.storage import default_storage
    from django.core.files.uploadedfile import SimpleUploadedFile
    from apps.projects.infrastructure.django.models import Project

    settings.MEDIA_ROOT = tmp_path
    owner = django_user_model.objects.create_user(
        email="cleanup@example.com",
        username="cleanup",
        password="LocalPass!234",
    )
    project = Project.objects.create(
        owner=owner,
        title="Cleanup",
        file=SimpleUploadedFile("cleanup.pdf", b"%PDF-1.4 cleanup", content_type="application/pdf"),
        file_size=16,
        content_type="application/pdf",
    )
    stored_name = project.file.name
    stored_path = Path(default_storage.path(stored_name))
    assert stored_path.exists()

    project.delete()

    assert not stored_path.exists()


@pytest.mark.django_db(transaction=True)
def test_cascading_user_deletion_removes_project_file(tmp_path, settings, django_user_model):
    from pathlib import Path

    from django.core.files.storage import default_storage
    from django.core.files.uploadedfile import SimpleUploadedFile
    from apps.projects.infrastructure.django.models import Project

    settings.MEDIA_ROOT = tmp_path
    owner = django_user_model.objects.create_user(
        email="cascade-cleanup@example.com",
        username="cascade_cleanup",
        password="LocalPass!234",
    )
    project = Project.objects.create(
        owner=owner,
        title="Cascade cleanup",
        file=SimpleUploadedFile("cascade.pdf", b"%PDF-1.4 cascade", content_type="application/pdf"),
        file_size=17,
        content_type="application/pdf",
    )
    stored_path = Path(default_storage.path(project.file.name))
    assert stored_path.exists()

    owner.delete()

    assert not stored_path.exists()



@pytest.mark.django_db(transaction=True)
def test_rolled_back_project_deletion_preserves_stored_file(tmp_path, settings, django_user_model):
    from pathlib import Path

    from django.core.files.storage import default_storage
    from django.core.files.uploadedfile import SimpleUploadedFile
    from django.db import transaction
    from apps.projects.infrastructure.django.models import Project

    settings.MEDIA_ROOT = tmp_path
    owner = django_user_model.objects.create_user(
        email="rollback-cleanup@example.com",
        username="rollback_cleanup",
        password="LocalPass!234",
    )
    project = Project.objects.create(
        owner=owner,
        title="Rollback cleanup",
        file=SimpleUploadedFile("rollback.pdf", b"%PDF-1.4 rollback", content_type="application/pdf"),
        file_size=17,
        content_type="application/pdf",
    )
    stored_name = project.file.name
    project_id = project.pk
    stored_path = Path(default_storage.path(stored_name))

    with pytest.raises(RuntimeError, match="rollback"):
        with transaction.atomic():
            project.delete()
            assert stored_path.exists()
            raise RuntimeError("rollback")

    assert Project.objects.filter(pk=project_id).exists()
    assert stored_path.exists()


@pytest.mark.parametrize(
    ("content", "content_type"),
    [
        (b"PK\x03\x04\x00\x00\x00\x00", "application/zip"),
        (b"PK\x05\x06\x00\x00\x00\x00", "application/zip"),
        (b"PK\x07\x08\x00\x00\x00\x00", "application/x-zip-compressed"),
        (b"\x89PNG\r\n\x1a\n", "image/png"),
        (b"\xff\xd8\xff\x00\x00\x00\x00\x00", "image/jpeg"),
    ],
)
def test_upload_signature_validation_accepts_real_binary_headers(content, content_type):
    from io import BytesIO

    from apps.projects.application.services import _matches_declared_content_type

    assert _matches_declared_content_type(BytesIO(content), content_type)
