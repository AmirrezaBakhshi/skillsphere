import pytest

from apps.users.application.services import GoogleAuthenticationService
from apps.users.domain.exceptions import InvalidCredentialsError
from apps.users.infrastructure.django.models import User
from apps.users.infrastructure.django.repositories import DjangoUserRepository


@pytest.mark.django_db
def test_google_login_links_verified_identity_to_existing_local_account():
    user = User.objects.create_user(
        email="owner@example.com",
        username="owner",
        password="LocalPass!234",
    )

    entity = GoogleAuthenticationService(DjangoUserRepository()).authenticate_or_register(
        email="owner@example.com",
        google_sub="google-sub-123",
        username_hint="owner",
    )

    user.refresh_from_db()
    assert entity.id == user.id
    assert user.google_sub == "google-sub-123"


@pytest.mark.django_db
def test_google_login_does_not_replace_an_existing_google_identity():
    user = User.objects.create_user(
        email="linked@example.com",
        username="linked",
        password="LocalPass!234",
        google_sub="original-google-sub",
    )

    service = GoogleAuthenticationService(DjangoUserRepository())
    with pytest.raises(InvalidCredentialsError):
        service.authenticate_or_register(
            email="linked@example.com",
            google_sub="different-google-sub",
            username_hint="linked",
        )

    user.refresh_from_db()
    assert user.google_sub == "original-google-sub"


@pytest.mark.django_db
def test_google_login_rejects_inactive_linked_account():
    User.objects.create_user(
        email="inactive@example.com",
        username="inactive",
        password="LocalPass!234",
        google_sub="inactive-google-sub",
        is_active=False,
    )

    service = GoogleAuthenticationService(DjangoUserRepository())
    with pytest.raises(InvalidCredentialsError):
        service.authenticate_or_register(
            email="inactive@example.com",
            google_sub="inactive-google-sub",
            username_hint="inactive",
        )


@pytest.mark.django_db
def test_google_login_creates_new_account_with_unusable_password():
    entity = GoogleAuthenticationService(DjangoUserRepository()).authenticate_or_register(
        email="new-google@example.com",
        google_sub="new-google-sub",
        username_hint="new.google",
    )

    user = User.objects.get(id=entity.id)
    assert user.email == "new-google@example.com"
    assert user.google_sub == "new-google-sub"
    assert not user.has_usable_password()
