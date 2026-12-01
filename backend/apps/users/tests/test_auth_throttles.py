import pytest
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_registration_throttle_returns_429_after_limit():
    client = APIClient()
    for index in range(5):
        response = client.post(
            "/api/v1/auth/register/",
            {"email": f"member{index}@example.com", "username": f"member{index}", "password": "S3curePass!23"},
            format="json",
        )
        assert response.status_code == 200

    response = client.post(
        "/api/v1/auth/register/",
        {"email": "member5@example.com", "username": "member5", "password": "S3curePass!23"},
        format="json",
    )
    assert response.status_code == 429


@pytest.mark.django_db
def test_login_throttle_returns_429_after_limit():
    client = APIClient()
    for _ in range(10):
        response = client.post(
            "/api/v1/auth/login/",
            {"email": "missing@example.com", "password": "InvalidPass!23"},
            format="json",
        )
        assert response.status_code == 401

    response = client.post(
        "/api/v1/auth/login/",
        {"email": "missing@example.com", "password": "InvalidPass!23"},
        format="json",
    )
    assert response.status_code == 429
