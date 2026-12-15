from channels.db import database_sync_to_async
from channels.testing import WebsocketCommunicator
from django.conf import settings
from django.test import TransactionTestCase
from rest_framework_simplejwt.tokens import AccessToken

from apps.accounts.models import User
from apps.appointments.services import cancel_appointment
from apps.appointments.tests import BookingTestMixin
from config.asgi import application


class WebSocketAccessTests(BookingTestMixin, TransactionTestCase):
    """Uses real commits, because Channels cannot share a test's transaction."""

    def setUp(self):
        self.create_records()
        self.patient, self.other_patient = self.create_patients(2)

    def open(self, origin=None):
        origin = origin or settings.CORS_ALLOWED_ORIGINS[0]
        return WebsocketCommunicator(
            application, "/ws/events/", headers=[(b"origin", origin.encode())]
        )

    async def log_in(self, user):
        socket = self.open()
        self.assertTrue((await socket.connect())[0])
        token = str(await database_sync_to_async(AccessToken.for_user)(user))
        await socket.send_json_to({"type": "authenticate", "token": token})
        self.assertEqual(await socket.receive_json_from(), {"type": "ready"})
        return socket

    async def assert_closed(self, socket, code):
        message = await socket.receive_output()
        self.assertEqual((message["type"], message["code"]), ("websocket.close", code))

    async def test_connections_are_authenticated_and_scoped(self):
        self.assertFalse((await self.open("https://evil.example").connect())[0])
        expired = AccessToken.for_user(self.patient.user)
        expired.set_exp(lifetime=-expired.lifetime)
        for message, code in (
            ({"type": "authenticate", "token": "invalid"}, 4401),
            ({"type": "authenticate", "token": str(expired)}, 4401),
            ({"type": "subscribe", "group": "admins"}, 4400),
        ):
            socket = self.open()
            await socket.connect()
            await socket.send_json_to(message)
            await self.assert_closed(socket, code)

        admin = await database_sync_to_async(User.objects.create_user)(
            "admin", role="ADMIN"
        )
        north, south = self.receptionists["north"], self.receptionists["south"]
        allowed = [
            await self.log_in(user)
            for user in (self.patient.user, self.doctors["north"].user, north, admin)
        ]
        refused = [
            await self.log_in(user)
            for user in (self.other_patient.user, self.doctors["south"].user, south)
        ]

        appointment = await database_sync_to_async(self.create_visit)("Private reason")
        await database_sync_to_async(cancel_appointment)(
            north, appointment.pk, "Private cancellation"
        )
        for socket in allowed:
            message = await socket.receive_json_from()
            self.assertEqual(message["event"]["type"], "appointment.cancelled")
            self.assertEqual(message["event"]["resource_id"], str(appointment.pk))
            self.assertNotIn("Private", str(message))
        for socket in refused:
            self.assertTrue(await socket.receive_nothing())

        # Changed access ends the connection, and with it every subscription.
        def move_clinic():
            north.clinic = south.clinic
            north.save()

        def change_password():
            self.patient.user.set_password("a different password")
            self.patient.user.save()

        for change, socket, code in (
            (move_clinic, allowed[2], 4403),
            (change_password, allowed[0], 4401),
        ):
            # Skip the notifications that came with the cancellation.
            while not await socket.receive_nothing():
                await socket.receive_output()
            await database_sync_to_async(change)()
            await self.assert_closed(socket, code)

    def create_visit(self, reason):
        return self.patient.appointments.create(
            availability_slot=self.create_slot("north"), reason_for_visit=reason
        )
