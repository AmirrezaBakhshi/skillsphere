from rest_framework.throttling import UserRateThrottle


class WebSocketTicketRateThrottle(UserRateThrottle):
    scope = "websocket_ticket"
