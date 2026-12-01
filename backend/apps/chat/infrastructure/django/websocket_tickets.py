import hashlib
import secrets
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.chat.infrastructure.django.models import WebSocketTicket

WEBSOCKET_TICKET_TTL_SECONDS = 30


def _digest(raw_ticket: str) -> str:
    return hashlib.sha256(raw_ticket.encode("utf-8")).hexdigest()


def issue_websocket_ticket(user) -> str:
    if not user.is_authenticated or not user.is_active:
        raise ValueError("An active authenticated user is required.")

    raw_ticket = secrets.token_urlsafe(32)
    WebSocketTicket.objects.create(
        user=user,
        token_digest=_digest(raw_ticket),
        expires_at=timezone.now() + timedelta(seconds=WEBSOCKET_TICKET_TTL_SECONDS),
    )
    return raw_ticket


def consume_websocket_ticket(raw_ticket: str):
    """Atomically consume a short-lived ticket and return its active user once."""
    if not raw_ticket or len(raw_ticket) > 128:
        return None

    now = timezone.now()
    with transaction.atomic():
        ticket = (
            WebSocketTicket.objects.select_related("user")
            .filter(
                token_digest=_digest(raw_ticket),
                consumed_at__isnull=True,
                expires_at__gt=now,
                user__is_active=True,
            )
            .first()
        )
        if ticket is None:
            return None

        # The conditional update is the single-use gate. Concurrent
        # handshakes may both read the row, but only one can change
        # consumed_at while it is still NULL.
        updated = WebSocketTicket.objects.filter(
            pk=ticket.pk,
            consumed_at__isnull=True,
            expires_at__gt=now,
            user__is_active=True,
        ).update(consumed_at=now)
        if updated != 1:
            return None

        return ticket.user
