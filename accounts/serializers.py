from rest_framework import serializers
from rest_framework.validators import UniqueValidator

from .models import User

STAFF_SIGNUP_ROLES = [
    (User.Role.REPORTER, User.Role.REPORTER.label),
    (User.Role.EDITOR, User.Role.EDITOR.label),
]


class SignupSerializer(serializers.Serializer):
    email = serializers.EmailField(
        validators=[UniqueValidator(queryset=User.objects.all())]
    )
    password = serializers.CharField(write_only=True, min_length=8)
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")


class StaffSignupSerializer(serializers.Serializer):
    email = serializers.EmailField(
        validators=[UniqueValidator(queryset=User.objects.all())]
    )
    password = serializers.CharField(write_only=True, min_length=8)
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    role = serializers.ChoiceField(choices=STAFF_SIGNUP_ROLES, default=User.Role.REPORTER)
    area = serializers.CharField(max_length=100, required=False, allow_blank=True, allow_null=True, default=None)


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)


class RoleUpdateSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=User.Role.choices)
    area = serializers.CharField(max_length=100, required=False, allow_blank=True, allow_null=True)


class UserResponseSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    email = serializers.EmailField(read_only=True)
    first_name = serializers.CharField(read_only=True)
    last_name = serializers.CharField(read_only=True)
    role = serializers.CharField(read_only=True)
    area = serializers.CharField(read_only=True, allow_null=True)
    is_active = serializers.BooleanField(read_only=True)
    is_pending_approval = serializers.BooleanField(read_only=True)
    created_at = serializers.DateTimeField(read_only=True)
