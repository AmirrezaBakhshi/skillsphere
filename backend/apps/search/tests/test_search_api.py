import pytest
from rest_framework.test import APIClient


@pytest.mark.django_db
@pytest.mark.parametrize("endpoint", ["/api/v1/search/projects/", "/api/v1/search/users/"])
def test_search_rejects_query_longer_than_limit(endpoint):
    response = APIClient().get(endpoint, {"q": "x" * 201})
    assert response.status_code == 400


@pytest.mark.django_db
@pytest.mark.parametrize("endpoint", ["/api/v1/search/projects/", "/api/v1/search/users/"])
def test_search_accepts_blank_query(endpoint):
    response = APIClient().get(endpoint, {"q": "   "})
    assert response.status_code == 200
    assert response.data == []
