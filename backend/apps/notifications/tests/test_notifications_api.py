import pytest


@pytest.mark.django_db
def test_registration_creates_a_welcome_notification(authed_client):
    response = authed_client.get("/api/v1/notifications/")

    assert response.status_code == 200
    verbs = [n["verb"] for n in response.data]
    assert "welcome" in verbs


@pytest.mark.django_db
def test_mark_notification_read(authed_client):
    notifications = authed_client.get("/api/v1/notifications/").data
    notification_id = notifications[0]["id"]

    response = authed_client.post(f"/api/v1/notifications/{notification_id}/read/")

    assert response.status_code == 200
    assert response.data["is_read"] is True


@pytest.mark.django_db
def test_marking_someone_elses_notification_404s(authed_client):
    response = authed_client.post("/api/v1/notifications/999999/read/")
    assert response.status_code == 404


@pytest.mark.django_db
def test_unread_filter(authed_client):
    notifications = authed_client.get("/api/v1/notifications/").data
    authed_client.post(f"/api/v1/notifications/{notifications[0]['id']}/read/")

    response = authed_client.get("/api/v1/notifications/?unread=true")
    assert all(not n["is_read"] for n in response.data)



@pytest.mark.django_db
def test_notification_list_is_bounded_and_supports_offset(authed_client):
    from django.contrib.auth import get_user_model
    from apps.notifications.infrastructure.django.models import Notification

    user = get_user_model().objects.get(email="test@example.com")
    Notification.objects.bulk_create([
        Notification(user=user, verb=f"test_{index}", message=f"Notification {index}")
        for index in range(60)
    ])

    default_page = authed_client.get("/api/v1/notifications/")
    assert default_page.status_code == 200
    assert len(default_page.data) == 50

    page = authed_client.get("/api/v1/notifications/?limit=10&offset=10")
    assert page.status_code == 200
    assert len(page.data) == 10
    assert set(item["id"] for item in page.data).isdisjoint(
        item["id"] for item in default_page.data[:10]
    )


@pytest.mark.django_db
@pytest.mark.parametrize(
    "query",
    ["?limit=0", "?limit=101", "?limit=abc", "?offset=-1", "?offset=abc", "?unread=yes"],
)
def test_invalid_notification_pagination_returns_400(authed_client, query):
    response = authed_client.get(f"/api/v1/notifications/{query}")
    assert response.status_code == 400
