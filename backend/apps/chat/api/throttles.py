from rest_framework.throttling import UserRateThrottle


class WebSocketTicketRateThrottle(UserRateThrottle):
    scope = "websocket_ticket"


from apps.chat.infrastructure.django.message_rate_limit import consume_chat_message_slot


class ChatMessageRateThrottle:
    """Shared per-user throttle for message creation endpoints."""

    def allow_request(self, request, view):
        self.allowed = consume_chat_message_slot(request.user.pk)
        return self.allowed

    def wait(self):
        return 60
