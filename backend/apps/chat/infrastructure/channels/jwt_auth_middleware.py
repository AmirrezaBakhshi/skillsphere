from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.middleware import BaseMiddleware
from django.contrib.auth.models import AnonymousUser

from apps.chat.infrastructure.django.websocket_tickets import consume_websocket_ticket


class WebSocketTicketAuthMiddleware(BaseMiddleware):
    """
    Authenticate a WebSocket with a short-lived, single-use ticket.

    The ticket is intentionally the only credential accepted in the URL.
    A reusable access JWT is never accepted in query parameters.
    """

    async def __call__(self, scope, receive, send):
        query_string = scope.get("query_string", b"").decode("ascii", errors="ignore")
        ticket = parse_qs(query_string).get("ticket", [None])[0]
        scope["user"] = (
            await self._get_user(ticket) if ticket else AnonymousUser()
        )
        return await super().__call__(scope, receive, send)

    @database_sync_to_async
    def _get_user(self, ticket):
        user = consume_websocket_ticket(ticket)
        return user if user is not None else AnonymousUser()


def WebSocketTicketAuthMiddlewareStack(inner):
    return WebSocketTicketAuthMiddleware(inner)
