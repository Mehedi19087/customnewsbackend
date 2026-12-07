from django.contrib.auth import authenticate
from django.db import IntegrityError
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied, ValidationError
from rest_framework_simplejwt.tokens import RefreshToken

from .models import User


def signup_reader(validated_data: dict) -> User:
    try:
        return User.objects.create_user(
            email=validated_data["email"],
            password=validated_data["password"],
            first_name=validated_data.get("first_name", ""),
            last_name=validated_data.get("last_name", ""),
            role=User.Role.READER,
            is_pending_approval=False,
        )
    except IntegrityError as exc:
        if "email" in str(exc).lower():
            raise ValidationError({"email": "A user with this email already exists."})
        raise ValidationError({"non_field_errors": ["Could not create user."]})


def signup_staff(validated_data: dict) -> User:
    try:
        return User.objects.create_user(
            email=validated_data["email"],
            password=validated_data["password"],
            first_name=validated_data.get("first_name", ""),
            last_name=validated_data.get("last_name", ""),
            role=validated_data.get("role", User.Role.REPORTER),
            area=validated_data.get("area"),
            is_pending_approval=True,
        )
    except IntegrityError as exc:
        if "email" in str(exc).lower():
            raise ValidationError({"email": "A user with this email already exists."})
        raise ValidationError({"non_field_errors": ["Could not create staff user."]})


def authenticate_user(email: str, password: str) -> dict:
    user = authenticate(email=email.strip().lower(), password=password)
    if user is None:
        raise AuthenticationFailed("Invalid email or password.")
    if not user.is_active:
        raise PermissionDenied("This account is inactive.")
    if user.is_pending_approval:
        raise PermissionDenied("Your staff account is pending approval.")

    refresh = RefreshToken.for_user(user)
    return {
        "user": user,
        "access": str(refresh.access_token),
        "refresh": str(refresh),
    }


def approve_staff_user(user_id: int) -> User:
    user = get_object_or_404(User, pk=user_id)
    if not user.is_pending_approval:
        raise ValidationError({"detail": "User is already approved."})

    user.is_pending_approval = False
    user.is_active = True
    user.save(update_fields=["is_pending_approval", "is_active", "updated_at"])
    return user


def update_user_role(user_id: int, actor: User, validated_data: dict) -> User:
    user = get_object_or_404(User, pk=user_id)
    new_role = validated_data["role"]

    if new_role == User.Role.OWNER and actor.role != User.Role.OWNER:
        raise PermissionDenied("Only Owner can assign the Owner role.")
    if user.role == User.Role.OWNER and actor.role != User.Role.OWNER:
        raise PermissionDenied("Only Owner can modify another Owner.")

    user.role = new_role
    update_fields = ["role", "updated_at"]
    if "area" in validated_data:
        user.area = validated_data["area"]
        update_fields.append("area")

    user.save(update_fields=update_fields)
    return user
