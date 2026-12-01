from unittest.mock import patch

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db.models.fields.files import FieldFile

from apps.projects.infrastructure.django.models import Project
from apps.projects.tasks import process_uploaded_project_task


@pytest.fixture
def project(db, django_user_model):
    owner = django_user_model.objects.create_user(
        email="processor@example.com",
        username="processor",
        password="LocalPass!234",
    )
    uploaded = SimpleUploadedFile(
        "retry.pdf", b"%PDF-1.4 test content", content_type="application/pdf"
    )
    return Project.objects.create(
        owner=owner,
        title="Retry test",
        file=uploaded,
        file_size=uploaded.size,
        content_type="application/pdf",
        status="pending",
    )


@pytest.mark.django_db
def test_transient_processing_failure_keeps_project_processing(project):
    with (
        patch.object(FieldFile, "open", side_effect=OSError("temporary storage failure")),
        patch.object(process_uploaded_project_task, "retry", side_effect=RuntimeError("retry scheduled")),
        patch("apps.projects.tasks.create_notification_task.delay") as notify,
    ):
        with pytest.raises(RuntimeError, match="retry scheduled"):
            process_uploaded_project_task.run(str(project.id))

    project.refresh_from_db()
    assert project.status == "processing"
    notify.assert_not_called()


@pytest.mark.django_db
def test_processing_marks_project_rejected_only_after_retries_exhausted(project):
    process_uploaded_project_task.push_request(retries=process_uploaded_project_task.max_retries)
    try:
        with (
            patch.object(FieldFile, "open", side_effect=OSError("permanent storage failure")),
            patch("apps.projects.tasks.create_notification_task.delay") as notify,
        ):
            with pytest.raises(OSError, match="permanent storage failure"):
                process_uploaded_project_task.run(str(project.id))
    finally:
        process_uploaded_project_task.pop_request()

    project.refresh_from_db()
    assert project.status == "rejected"
    notify.assert_called_once()
    assert notify.call_args.kwargs["verb"] == "project_processing_failed"
