from django.utils import timezone
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.authorization import notifications_for
from apps.accounts.permissions import ActionPermissionsMixin
from apps.api import (
    INVALID_INPUT,
    NOT_FOUND,
    UNAUTHORIZED,
    StandardPagination,
    read_filters,
)
from apps.notifications.facade import notifications
from apps.notifications.models import Notification
from apps.notifications.serializers import (
    NotificationFilterSerializer,
    NotificationSerializer,
)


# Everyone, including admins, reaches only their own notifications.
@extend_schema(tags=["notifications"])
class NotificationViewSet(ActionPermissionsMixin, viewsets.GenericViewSet):
    queryset = Notification.objects.none()
    serializer_class = NotificationSerializer
    pagination_class = StandardPagination
    lookup_value_converter = "uuid"
    permissions_by_action = {
        "list": [IsAuthenticated],
        "unread_count": [IsAuthenticated],
        "mark_read": [IsAuthenticated],
        "mark_all_read": [IsAuthenticated],
    }

    def get_queryset(self):
        return notifications_for(self.request.user).order_by("-created_at", "pk")

    @extend_schema(
        summary="List your notifications, newest first",
        parameters=[NotificationFilterSerializer],
        responses={
            200: NotificationSerializer(many=True),
            400: INVALID_INPUT,
            401: UNAUTHORIZED,
        },
    )
    def list(self, request):
        filters = read_filters(NotificationFilterSerializer, request)
        queryset = self.get_queryset()
        if "is_read" in filters:
            queryset = queryset.filter(is_read=filters["is_read"])
        page = self.paginate_queryset(queryset)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    @extend_schema(
        summary="Count your unread notifications",
        responses={
            200: inline_serializer(
                "UnreadCount", {"unread_count": serializers.IntegerField()}
            ),
            401: UNAUTHORIZED,
        },
    )
    @action(detail=False, url_path="unread-count")
    def unread_count(self, request):
        unread = self.get_queryset().filter(is_read=False)
        return Response({"unread_count": unread.count()})

    @extend_schema(
        summary="Mark a notification as read",
        description="Marking it again changes nothing.",
        request=None,
        responses={200: NotificationSerializer, 401: UNAUTHORIZED, 404: NOT_FOUND},
    )
    @action(detail=True, methods=["post"], url_path="mark-read")
    def mark_read(self, request, pk):
        notification = self.get_object()
        if self._mark_read(self.get_queryset().filter(pk=notification.pk)):
            notifications.notifications_read(request.user, notification)
        notification.refresh_from_db()
        return Response(self.get_serializer(notification).data)

    @extend_schema(
        summary="Mark all your notifications as read",
        request=None,
        responses={
            200: inline_serializer(
                "MarkAllRead", {"updated": serializers.IntegerField()}
            ),
            401: UNAUTHORIZED,
        },
    )
    @action(detail=False, methods=["post"], url_path="mark-all-read")
    def mark_all_read(self, request):
        updated = self._mark_read(self.get_queryset())
        if updated:
            notifications.notifications_read(request.user)
        return Response({"updated": updated})

    def _mark_read(self, queryset):
        # Only unread rows, so the first read time is kept.
        return queryset.filter(is_read=False).update(
            is_read=True, read_at=timezone.now()
        )
