import hashlib

from django.core.cache import cache

MESSAGE_LIMIT = 20
MESSAGE_WINDOW_SECONDS = 60


def consume_chat_message_slot(user_id) -> bool:
    """Atomically consume one per-user message slot in a shared fixed window."""
    digest = hashlib.sha256(str(user_id).encode("utf-8")).hexdigest()
    key = f"chat:message-rate:{digest}"

    if cache.add(key, 1, timeout=MESSAGE_WINDOW_SECONDS):
        return True

    try:
        count = cache.incr(key)
    except ValueError:
        # The key may expire between add() and incr(); attempt to create a
        # fresh window rather than failing an otherwise valid message.
        return cache.add(key, 1, timeout=MESSAGE_WINDOW_SECONDS)

    return count <= MESSAGE_LIMIT
