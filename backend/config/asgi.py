import os

import django
from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")
django.setup()

django_asgi_app = get_asgi_application()

# Imported after Django setup because these modules import Django models.
from channels.routing import ProtocolTypeRouter, URLRouter  # noqa: E402

from apps.chat.infrastructure.channels.jwt_auth_middleware import (  # noqa: E402
    WebSocketTicketAuthMiddlewareStack,
)
from apps.chat.infrastructure.channels.routing import websocket_urlpatterns  # noqa: E402

application = ProtocolTypeRouter(
    {
        "http": django_asgi_app,
        "websocket": WebSocketTicketAuthMiddlewareStack(URLRouter(websocket_urlpatterns)),
    }
)
