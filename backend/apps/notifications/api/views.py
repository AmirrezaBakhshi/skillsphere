from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.notifications.api.serializers import NotificationSerializer
from apps.notifications.application.services import (
    ListNotificationsService,
    MarkNotificationReadService,
)
from apps.notifications.infrastructure.django.repositories import DjangoNotificationRepository

_repository = DjangoNotificationRepository()


class NotificationListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        unread_value = request.query_params.get("unread", "false")
        if unread_value not in {"true", "false"}:
            return Response({"detail": "unread must be 'true' or 'false'"}, status=400)

        try:
            limit = int(request.query_params.get("limit", 50))
            offset = int(request.query_params.get("offset", 0))
            if not 1 <= limit <= 100 or not 0 <= offset <= 10000:
                raise ValueError
        except (TypeError, ValueError):
            return Response(
                {"detail": "limit must be 1-100 and offset must be between 0 and 10000"},
                status=400,
            )

        unread_only = unread_value == "true"
        service = ListNotificationsService(repository=_repository)
        entries = service.list_for_user(
            request.user.id, unread_only=unread_only, limit=limit, offset=offset
        )
        data = NotificationSerializer([e.__dict__ for e in entries], many=True).data
        return Response(data)


class NotificationMarkReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, notification_id: int):
        service = MarkNotificationReadService(repository=_repository)
        entity = service.mark_read(notification_id=notification_id, user_id=request.user.id)
        return Response(NotificationSerializer(entity.__dict__).data)
