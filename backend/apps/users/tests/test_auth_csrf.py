import pytest
from rest_framework.test import APIClient

from apps.users.infrastructure.django.models import User


@pytest.mark.django_db
def test_csrf_bootstrap_returns_token_and_sets_cookie():
    client = APIClient(enforce_csrf_checks=True)

    response = client.get("/api/v1/auth/csrf/")

    assert response.status_code == 200
    assert response.data["csrfToken"]
    assert "csrftoken" in response.cookies


@pytest.mark.django_db
@pytest.mark.parametrize(
    "path,payload",
    [
        ("/api/v1/auth/register/", {"email": "new@example.com", "username": "new-user", "password": "CorrectPass!23"}),
        ("/api/v1/auth/login/", {"email": "csrf@example.com", "password": "CorrectPass!23"}),
        ("/api/v1/auth/google/", {"id_token": "invalid"}),
        ("/api/v1/auth/refresh/", {}),
        ("/api/v1/auth/logout/", {}),
    ],
)
def test_auth_cookie_endpoints_reject_missing_csrf_token(path, payload):
    client = APIClient(enforce_csrf_checks=True)
    User.objects.create_user(
        email="csrf@example.com",
        username="csrf-user",
        password="CorrectPass!23",
    )

    response = client.post(path, payload, format="json")

    assert response.status_code == 403


@pytest.mark.django_db
def test_login_accepts_csrf_token_from_bootstrap_endpoint():
    client = APIClient(enforce_csrf_checks=True)
    User.objects.create_user(
        email="csrf-login@example.com",
        username="csrf-login",
        password="CorrectPass!23",
    )

    bootstrap = client.get("/api/v1/auth/csrf/")
    csrf_token = bootstrap.data["csrfToken"]
    response = client.post(
        "/api/v1/auth/login/",
        {"email": "csrf-login@example.com", "password": "CorrectPass!23"},
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )

    assert response.status_code == 200
    assert response.data["access"]
    assert "ss_refresh_token" in response.cookies
