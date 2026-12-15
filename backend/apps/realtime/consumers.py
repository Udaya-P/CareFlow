import asyncio
import json
import logging

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from django.utils import timezone
from redis.exceptions import RedisError
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import TokenError

from apps.realtime.groups import groups_for

logger = logging.getLogger(__name__)

AUTH_TIMEOUT = 5
# Finds changes whose session.check message was lost.
RECHECK_INTERVAL = 60
MAX_MESSAGE_LENGTH = 4096

# Close codes 4000–4999 are for applications.
BAD_MESSAGE = 4400
NOT_AUTHENTICATED = 4401
ACCESS_CHANGED = 4403
SERVER_ERROR = 4500


@database_sync_to_async
def authenticate(raw_token):
    """Check an access token exactly as the REST API does."""
    authentication = JWTAuthentication()
    token = authentication.get_validated_token(raw_token)
    return token, groups_for(authentication.get_user(token))


@database_sync_to_async
def current_groups(token):
    """Load the user again, which also checks their password and activity."""
    return groups_for(JWTAuthentication().get_user(token))


class EventConsumer(AsyncWebsocketConsumer):
    """Forwards events to one client.

    The first message must be {"type": "authenticate", "token": <access token>}.
    Until then the connection belongs to no group. Clients cannot ask for a
    group: the server chooses them from the user's database record.
    """

    async def __call__(self, scope, receive, send):
        self.token = None
        self.joined = frozenset()
        self.timer = None
        try:
            await super().__call__(scope, receive, send)
        except (RedisError, OSError) as error:
            # Events cannot arrive any more. The client polls and reconnects.
            logger.error("Lost the channel layer: %s.", type(error).__name__)
            await send({"type": "websocket.close", "code": SERVER_ERROR})
        finally:
            if self.timer:
                self.timer.cancel()

    async def connect(self):
        await self.accept()
        self.timer = asyncio.create_task(self.close_if_silent())

    async def disconnect(self, code):
        await self.leave_groups()

    async def receive(self, text_data=None, bytes_data=None):
        try:
            if text_data is None or len(text_data) > MAX_MESSAGE_LENGTH:
                raise ValueError
            message = json.loads(text_data)
            kind = message["type"]
        except (ValueError, KeyError, TypeError, RecursionError):
            return await self.end(BAD_MESSAGE)

        if kind == "authenticate" and self.token is None:
            await self.start(message.get("token"))
        elif kind == "ping" and self.token is not None:
            await self.send_json({"type": "pong"})
        else:
            await self.end(BAD_MESSAGE)

    async def start(self, raw_token):
        self.timer.cancel()
        try:
            if not isinstance(raw_token, str):
                raise AuthenticationFailed
            token, groups = await authenticate(raw_token.encode())
        except (AuthenticationFailed, TokenError):
            return await self.end(NOT_AUTHENTICATED)
        if not groups:
            return await self.end(ACCESS_CHANGED)

        self.token = token
        for group in groups:
            await self.channel_layer.group_add(group, self.channel_name)
            self.joined |= {group}
        # The user may have changed before the groups could deliver that news.
        if await self.check_access():
            self.timer = asyncio.create_task(self.watch_access())
            await self.send_json({"type": "ready"})

    # Channel layer messages.

    async def event_message(self, message):
        if self.joined:
            await self.send_json({"type": "event", "event": message["payload"]})

    async def session_check(self, message):
        await self.check_access()

    # Access.

    async def check_access(self):
        """End the connection unless the user still has the same access."""
        if not self.joined:
            return False
        try:
            groups = await current_groups(self.token)
        except AuthenticationFailed:
            await self.end(NOT_AUTHENTICATED)
            return False
        except Exception as error:
            # Access that cannot be checked is not assumed.
            logger.error("Could not check a connection: %s.", type(error).__name__)
            await self.end(SERVER_ERROR)
            return False
        if groups != self.joined:
            await self.end(ACCESS_CHANGED)
            return False
        return True

    async def close_if_silent(self):
        await asyncio.sleep(AUTH_TIMEOUT)
        await self.end(NOT_AUTHENTICATED)

    async def watch_access(self):
        while True:
            remaining = self.token["exp"] - timezone.now().timestamp()
            if remaining <= 0:
                return await self.end(NOT_AUTHENTICATED)
            await asyncio.sleep(min(remaining, RECHECK_INTERVAL))
            if remaining > RECHECK_INTERVAL and not await self.check_access():
                return

    async def end(self, code):
        """Stop receiving events at once, then close."""
        try:
            await self.leave_groups()
        finally:
            await self.close(code)

    async def leave_groups(self):
        groups, self.joined = self.joined, frozenset()
        for group in groups:
            await self.channel_layer.group_discard(group, self.channel_name)

    async def send_json(self, content):
        await self.send(text_data=json.dumps(content))
