from drf_spectacular.utils import OpenApiExample, OpenApiResponse, extend_schema
from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from apps.accounts import services
from apps.accounts.models import User
from apps.accounts.serializers import (
    ChangePasswordSerializer,
    CurrentUserSerializer,
    LoginSerializer,
    LogoutSerializer,
    MessageSerializer,
    RefreshSerializer,
    RegisterSerializer,
    UserSerializer,
)

TAGS = ["auth"]
INVALID_INPUT = OpenApiResponse(description="The request data is not valid.")
UNAUTHORIZED = OpenApiResponse(description="The credentials or token are not valid.")
THROTTLED = OpenApiResponse(description="Too many requests. Try again later.")

EXAMPLE_USER = {
    "id": "00000000-0000-0000-0000-000000000000",
    "username": "newpatient",
    "email": "newpatient@example.com",
    "first_name": "Asha",
    "last_name": "Sharma",
    "role": "PATIENT",
}


class RegisterView(generics.CreateAPIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = "register"
    serializer_class = RegisterSerializer

    @extend_schema(
        tags=TAGS,
        summary="Register as a patient",
        responses={201: UserSerializer, 400: INVALID_INPUT, 429: THROTTLED},
        examples=[
            OpenApiExample(
                "New patient",
                request_only=True,
                value={
                    "username": "newpatient",
                    "email": "newpatient@example.com",
                    "first_name": "Asha",
                    "last_name": "Sharma",
                    "phone_number": "9000000001",
                    "password": "<password>",
                    "confirm_password": "<password>",
                },
            ),
            OpenApiExample("Registered", response_only=True, value=EXAMPLE_USER),
        ],
    )
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class LoginView(TokenObtainPairView):
    throttle_scope = "login"
    serializer_class = LoginSerializer

    @extend_schema(
        tags=TAGS,
        summary="Log in with a username and password",
        responses={
            200: LoginSerializer,
            400: INVALID_INPUT,
            401: UNAUTHORIZED,
            429: THROTTLED,
        },
        examples=[
            OpenApiExample(
                "Credentials",
                request_only=True,
                value={"username": "newpatient", "password": "<password>"},
            ),
            OpenApiExample(
                "Logged in",
                response_only=True,
                status_codes=["200"],
                value={
                    "access": "<access-token>",
                    "refresh": "<refresh-token>",
                    "user": EXAMPLE_USER,
                },
            ),
        ],
    )
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


class RefreshView(TokenRefreshView):
    throttle_scope = "token_refresh"
    serializer_class = RefreshSerializer

    @extend_schema(
        tags=TAGS,
        summary="Exchange a refresh token for a new token pair",
        description="The refresh token you send stops working. Store the new one.",
        responses={
            200: OpenApiResponse(
                RefreshSerializer, description="A new access and refresh token."
            ),
            400: INVALID_INPUT,
            401: UNAUTHORIZED,
            429: THROTTLED,
        },
        examples=[
            OpenApiExample(
                "Refresh token", request_only=True, value={"refresh": "<refresh-token>"}
            ),
            OpenApiExample(
                "New tokens",
                response_only=True,
                status_codes=["200"],
                value={"access": "<access-token>", "refresh": "<new-refresh-token>"},
            ),
        ],
    )
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


class LogoutView(generics.GenericAPIView):
    # The refresh token is the credential. An access token is optional.
    permission_classes = [AllowAny]
    throttle_scope = "logout"
    serializer_class = LogoutSerializer

    @extend_schema(
        tags=TAGS,
        summary="Log out by revoking a refresh token",
        description=(
            "An access token is optional. If one is sent, it must be valid and "
            "belong to the same user. Access tokens already issued keep working "
            "until they expire."
        ),
        responses={
            200: MessageSerializer,
            400: INVALID_INPUT,
            401: UNAUTHORIZED,
            403: OpenApiResponse(
                description="The refresh token belongs to another user."
            ),
            429: THROTTLED,
        },
    )
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = request.user if request.user.is_authenticated else None
        try:
            services.revoke_refresh_token(serializer.validated_data["refresh"], user)
        except TokenError as error:
            raise InvalidToken(error.args[0]) from None
        return Response({"detail": "You are logged out."})


class CurrentUserView(generics.RetrieveAPIView):
    serializer_class = CurrentUserSerializer

    def get_object(self):
        return User.objects.select_related(
            "clinic", "patient_profile", "doctor_profile__department__clinic"
        ).get(pk=self.request.user.pk)

    @extend_schema(
        tags=TAGS,
        summary="Get the current user",
        responses={200: CurrentUserSerializer, 401: UNAUTHORIZED},
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class ChangePasswordView(generics.GenericAPIView):
    throttle_scope = "change_password"
    serializer_class = ChangePasswordSerializer

    @extend_schema(
        tags=TAGS,
        summary="Change your password",
        description="Every existing access and refresh token stops working.",
        responses={
            200: MessageSerializer,
            400: INVALID_INPUT,
            401: UNAUTHORIZED,
            429: THROTTLED,
        },
    )
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.change_password(
            request.user,
            serializer.validated_data["old_password"],
            serializer.validated_data["new_password"],
        )
        return Response({"detail": "Your password has changed. Log in again."})
