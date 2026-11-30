import pytest
from channels.db import database_sync_to_async
from channels.routing import URLRouter
from channels.testing import WebsocketCommunicator
from rest_framework.test import APIClient

from apps.chat.infrastructure.channels.jwt_auth_middleware import WebSocketTicketAuthMiddlewareStack
from apps.chat.infrastructure.channels.routing import websocket_urlpatterns

application = WebSocketTicketAuthMiddlewareStack(URLRouter(websocket_urlpatterns))


@database_sync_to_async
def _deactivate_user(user_id):
    from apps.users.infrastructure.django.models import User

    User.objects.filter(id=user_id).update(is_active=False)


def _register_sync(email, username):
    client = APIClient()
    response = client.post(
        "/api/v1/auth/register/",
        {"email": email, "username": username, "password": "S3curePass!23"},
        format="json",
    )
    assert response.status_code == 200
    return response.data["user"]["id"], response.data["access"]


@database_sync_to_async
def _register(email, username):
    return _register_sync(email, username)


@database_sync_to_async
def _start_conversation(access_token, other_user_id):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
    response = client.post("/api/v1/chat/start/", {"other_user_id": other_user_id}, format="json")
    assert response.status_code == 201
    return response.data["id"]


@database_sync_to_async
def _issue_ticket(access_token):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
    response = client.post("/api/v1/chat/ws-ticket/", {}, format="json")
    assert response.status_code == 201
    assert response.data["expires_in"] == 30
    return response.data["ticket"]


@pytest.mark.django_db(transaction=True)
async def test_two_users_exchange_messages_over_websocket():
    _, access_a = await _register("amy@example.com", "amy")
    user_b_id, access_b = await _register("devon@example.com", "devon")
    conversation_id = await _start_conversation(access_a, user_b_id)

    ticket_a = await _issue_ticket(access_a)
    communicator_a = WebsocketCommunicator(application, f"/ws/chat/{conversation_id}/?ticket={ticket_a}")
    connected_a, _ = await communicator_a.connect()
    assert connected_a

    ticket_b = await _issue_ticket(access_b)
    communicator_b = WebsocketCommunicator(application, f"/ws/chat/{conversation_id}/?ticket={ticket_b}")
    connected_b, _ = await communicator_b.connect()
    assert connected_b

    await communicator_a.send_json_to({"body": "hey devon!"})
    response_a = await communicator_a.receive_json_from()
    response_b = await communicator_b.receive_json_from()
    assert response_a["message"]["body"] == "hey devon!"
    assert response_b["message"]["body"] == "hey devon!"
    assert response_a["message"]["sender_username"] == "amy"
    await communicator_a.disconnect()
    await communicator_b.disconnect()


@pytest.mark.django_db(transaction=True)
async def test_non_participant_connection_is_rejected():
    _, access_a = await _register("amy@example.com", "amy")
    user_b_id, _ = await _register("devon@example.com", "devon")
    _, access_c = await _register("theo@example.com", "theo")
    conversation_id = await _start_conversation(access_a, user_b_id)
    ticket_c = await _issue_ticket(access_c)
    communicator = WebsocketCommunicator(application, f"/ws/chat/{conversation_id}/?ticket={ticket_c}")
    connected, _ = await communicator.connect()
    assert connected is False


@pytest.mark.django_db(transaction=True)
async def test_missing_ticket_is_rejected():
    _, access_a = await _register("amy@example.com", "amy")
    user_b_id, _ = await _register("devon@example.com", "devon")
    conversation_id = await _start_conversation(access_a, user_b_id)
    communicator = WebsocketCommunicator(application, f"/ws/chat/{conversation_id}/")
    connected, _ = await communicator.connect()
    assert connected is False


@pytest.mark.django_db(transaction=True)
async def test_reused_ticket_is_rejected():
    _, access_a = await _register("amy@example.com", "amy")
    user_b_id, _ = await _register("devon@example.com", "devon")
    conversation_id = await _start_conversation(access_a, user_b_id)
    ticket = await _issue_ticket(access_a)

    first = WebsocketCommunicator(application, f"/ws/chat/{conversation_id}/?ticket={ticket}")
    connected, _ = await first.connect()
    assert connected
    await first.disconnect()

    second = WebsocketCommunicator(application, f"/ws/chat/{conversation_id}/?ticket={ticket}")
    connected, _ = await second.connect()
    assert connected is False


@pytest.mark.django_db(transaction=True)
async def test_access_jwt_query_parameter_is_rejected():
    _, access_a = await _register("amy@example.com", "amy")
    user_b_id, _ = await _register("devon@example.com", "devon")
    conversation_id = await _start_conversation(access_a, user_b_id)
    communicator = WebsocketCommunicator(application, f"/ws/chat/{conversation_id}/?token={access_a}")
    connected, _ = await communicator.connect()
    assert connected is False


@pytest.mark.django_db(transaction=True)
async def test_empty_message_returns_error_not_broadcast():
    _, access_a = await _register("amy@example.com", "amy")
    user_b_id, _ = await _register("devon@example.com", "devon")
    conversation_id = await _start_conversation(access_a, user_b_id)
    ticket = await _issue_ticket(access_a)
    communicator = WebsocketCommunicator(application, f"/ws/chat/{conversation_id}/?ticket={ticket}")
    connected, _ = await communicator.connect()
    assert connected
    await communicator.send_json_to({"body": "   "})
    response = await communicator.receive_json_from()
    assert response["type"] == "error"
    await communicator.disconnect()


@pytest.mark.django_db(transaction=True)
async def test_inactive_user_cannot_obtain_websocket_ticket():
    user_id, access_token = await _register("inactive@example.com", "inactive")
    await _deactivate_user(user_id)
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
    response = await database_sync_to_async(client.post)("/api/v1/chat/ws-ticket/", {}, format="json")
    assert response.status_code in (401, 403)



@pytest.mark.django_db(transaction=True)
async def test_websocket_message_rate_limit_is_shared_and_enforced():
    _, access_a = await _register("rate-a@example.com", "rate_a")
    user_b_id, access_b = await _register("rate-b@example.com", "rate_b")
    conversation_id = await _start_conversation(access_a, user_b_id)

    ticket_a = await _issue_ticket(access_a)
    ticket_b = await _issue_ticket(access_b)
    communicator_a = WebsocketCommunicator(
        application, f"/ws/chat/{conversation_id}/?ticket={ticket_a}"
    )
    communicator_b = WebsocketCommunicator(
        application, f"/ws/chat/{conversation_id}/?ticket={ticket_b}"
    )
    connected_a, _ = await communicator_a.connect()
    connected_b, _ = await communicator_b.connect()
    assert connected_a and connected_b

    for index in range(20):
        await communicator_a.send_json_to({"body": f"message {index}"})
        sender_event = await communicator_a.receive_json_from()
        recipient_event = await communicator_b.receive_json_from()
        assert sender_event["type"] == "message"
        assert recipient_event["type"] == "message"

    await communicator_a.send_json_to({"body": "rate limited"})
    rejected = await communicator_a.receive_json_from()
    assert rejected == {
        "type": "error",
        "detail": "Message rate limit exceeded",
    }

    await communicator_a.disconnect()
    await communicator_b.disconnect()



@pytest.mark.django_db(transaction=True)
async def test_websocket_rejects_non_object_and_non_text_payloads():
    _, access_a = await _register("payload-a@example.com", "payload_a")
    user_b_id, _ = await _register("payload-b@example.com", "payload_b")
    conversation_id = await _start_conversation(access_a, user_b_id)
    ticket = await _issue_ticket(access_a)
    communicator = WebsocketCommunicator(
        application, f"/ws/chat/{conversation_id}/?ticket={ticket}"
    )
    connected, _ = await communicator.connect()
    assert connected

    await communicator.send_json_to(["not", "an", "object"])
    response = await communicator.receive_json_from()
    assert response == {
        "type": "error",
        "detail": "Message payload must be an object",
    }

    await communicator.send_json_to({"body": {"unexpected": "object"}})
    response = await communicator.receive_json_from()
    assert response == {
        "type": "error",
        "detail": "Message body must be text",
    }

    await communicator.disconnect()
