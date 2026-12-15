from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers
from rest_framework_simplejwt.serializers import (
    TokenObtainPairSerializer,
    TokenRefreshSerializer,
)

from apps.accounts import services
from apps.accounts.models import User


class PasswordField(serializers.CharField):
    """A write-only password. Spaces are kept because they may be part of it."""

    def __init__(self, **kwargs):
        super().__init__(
            write_only=True,
            trim_whitespace=False,
            max_length=128,
            style={"input_type": "password"},
            **kwargs,
        )


def check_new_password(password, confirmation, user, field):
    if password != confirmation:
        raise serializers.ValidationError(
            {"confirm_password": ["The passwords do not match."]}
        )
    try:
        validate_password(password, user)
    except DjangoValidationError as error:
        raise serializers.ValidationError({field: error.messages}) from None


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "username", "email", "first_name", "last_name", "role"]
        read_only_fields = fields


class RegisterSerializer(serializers.ModelSerializer):
    password = PasswordField()
    confirm_password = PasswordField()

    class Meta:
        model = User
        fields = [
            "username",
            "email",
            "first_name",
            "last_name",
            "phone_number",
            "password",
            "confirm_password",
        ]
        extra_kwargs = {
            name: {"required": True, "allow_blank": False}
            for name in ("email", "first_name", "last_name", "phone_number")
        }

    def validate_username(self, username):
        username = User.normalize_username(username)
        if User.objects.filter(username__iexact=username).exists():
            raise serializers.ValidationError(
                "A user with that username already exists."
            )
        return username

    def validate_email(self, email):
        if User.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError(
                "A user with that email address already exists."
            )
        return email

    def validate(self, attrs):
        # Refuse fields such as role and is_staff instead of ignoring them.
        unexpected = set(self.initial_data) - set(self.fields)
        if unexpected:
            raise serializers.ValidationError(
                {name: ["This field is not allowed."] for name in sorted(unexpected)}
            )
        confirmation = attrs.pop("confirm_password")
        account = {name: value for name, value in attrs.items() if name != "password"}
        check_new_password(
            attrs["password"], confirmation, User(**account), field="password"
        )
        return attrs

    def create(self, validated_data):
        return services.register_patient(**validated_data)


class LoginSerializer(TokenObtainPairSerializer):
    refresh = serializers.CharField(read_only=True)
    access = serializers.CharField(read_only=True)
    user = UserSerializer(read_only=True)

    default_error_messages = {
        "no_active_account": "The username or password is incorrect."
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Simple JWT's own field removes spaces around the password.
        self.fields["password"] = PasswordField()

    @classmethod
    def get_token(cls, user):
        return services.issue_refresh_token(user)

    def validate(self, attrs):
        return {**super().validate(attrs), "user": UserSerializer(self.user).data}


class RefreshSerializer(TokenRefreshSerializer):
    def validate(self, attrs):
        # Simple JWT checks the token again here, while the user is locked.
        with services.locked_refresh_token(attrs["refresh"]):
            return super().validate(attrs)


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField(write_only=True)


class ChangePasswordSerializer(serializers.Serializer):
    old_password = PasswordField()
    new_password = PasswordField()
    confirm_password = PasswordField()

    def validate(self, attrs):
        if attrs["new_password"] == attrs["old_password"]:
            raise serializers.ValidationError(
                {"new_password": ["Choose a password you are not already using."]}
            )
        check_new_password(
            attrs["new_password"],
            attrs["confirm_password"],
            self.context["request"].user,
            field="new_password",
        )
        return attrs


class MessageSerializer(serializers.Serializer):
    detail = serializers.CharField(read_only=True)


class NamedRecordSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField()


class ProfileSerializer(serializers.Serializer):
    """Role-specific details. Only the fields for the user's role are present."""

    patient_id = serializers.UUIDField(required=False)
    doctor_id = serializers.UUIDField(required=False)
    department = NamedRecordSerializer(required=False)
    clinic = NamedRecordSerializer(required=False)


class CurrentUserSerializer(UserSerializer):
    profile = serializers.SerializerMethodField()

    class Meta(UserSerializer.Meta):
        fields = [*UserSerializer.Meta.fields, "phone_number", "profile"]
        read_only_fields = fields

    @extend_schema_field(ProfileSerializer(allow_null=True))
    def get_profile(self, user):
        if user.role == User.Role.PATIENT and hasattr(user, "patient_profile"):
            return {"patient_id": user.patient_profile.pk}
        if user.role == User.Role.DOCTOR and hasattr(user, "doctor_profile"):
            department = user.doctor_profile.department
            return {
                "doctor_id": user.doctor_profile.pk,
                "department": NamedRecordSerializer(department).data,
                "clinic": NamedRecordSerializer(department.clinic).data,
            }
        if user.role == User.Role.RECEPTIONIST:
            return {"clinic": NamedRecordSerializer(user.clinic).data}
        return None
