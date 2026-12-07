from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import User
from .permissions import IsApprovedUser, IsOwnerOrEIC
from .serializers import (
    LoginSerializer,
    RoleUpdateSerializer,
    SignupSerializer,
    StaffSignupSerializer,
    UserResponseSerializer,
)
from .services import (
    approve_staff_user,
    authenticate_user,
    signup_reader,
    signup_staff,
    update_user_role,
)


class SignupAPIView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = SignupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = signup_reader(serializer.validated_data)
        return Response(
            {
                "message": "Reader account created successfully.",
                "data": UserResponseSerializer(user).data,
            },
            status=status.HTTP_201_CREATED,
        )


class StaffSignupAPIView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = StaffSignupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = signup_staff(serializer.validated_data)
        return Response(
            {
                "message": "Staff account created and waiting for approval.",
                "data": UserResponseSerializer(user).data,
            },
            status=status.HTTP_201_CREATED,
        )


class LoginAPIView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = authenticate_user(
            email=serializer.validated_data["email"],
            password=serializer.validated_data["password"],
        )
        return Response(
            {
                "access": result["access"],
                "refresh": result["refresh"],
                "user": UserResponseSerializer(result["user"]).data,
            },
            status=status.HTTP_200_OK,
        )


class MeAPIView(APIView):
    permission_classes = [IsApprovedUser]

    def get(self, request):
        return Response(
            {"data": UserResponseSerializer(request.user).data},
            status=status.HTTP_200_OK,
        )


class UserListAPIView(APIView):
    permission_classes = [IsOwnerOrEIC]

    def get(self, request):
        queryset = User.objects.all()
        role = request.query_params.get("role")
        if role:
            queryset = queryset.filter(role=role)

        paginator = PageNumberPagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = UserResponseSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class PendingStaffListAPIView(APIView):
    permission_classes = [IsOwnerOrEIC]

    def get(self, request):
        queryset = User.objects.filter(is_pending_approval=True)
        serializer = UserResponseSerializer(queryset, many=True)
        return Response({"data": serializer.data}, status=status.HTTP_200_OK)


class ApproveStaffAPIView(APIView):
    permission_classes = [IsOwnerOrEIC]

    def post(self, request, pk):
        user = approve_staff_user(pk)
        return Response(
            {
                "message": "Staff user approved successfully.",
                "data": UserResponseSerializer(user).data,
            },
            status=status.HTTP_200_OK,
        )


class UserRoleUpdateAPIView(APIView):
    permission_classes = [IsOwnerOrEIC]

    def patch(self, request, pk):
        serializer = RoleUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = update_user_role(pk, request.user, serializer.validated_data)
        return Response(
            {
                "message": "User role updated successfully.",
                "data": UserResponseSerializer(user).data,
            },
            status=status.HTTP_200_OK,
        )
