from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    ApproveStaffAPIView,
    LoginAPIView,
    MeAPIView,
    PendingStaffListAPIView,
    SignupAPIView,
    StaffSignupAPIView,
    UserListAPIView,
    UserRoleUpdateAPIView,
)

urlpatterns = [
    path("signup/", SignupAPIView.as_view(), name="accounts-signup"),
    path("staff/signup/", StaffSignupAPIView.as_view(), name="accounts-staff-signup"),
    path("login/", LoginAPIView.as_view(), name="accounts-login"),
    path("token/refresh/", TokenRefreshView.as_view(), name="accounts-token-refresh"),
    path("me/", MeAPIView.as_view(), name="accounts-me"),
    path("users/", UserListAPIView.as_view(), name="accounts-user-list"),
    path("users/pending/", PendingStaffListAPIView.as_view(), name="accounts-pending-users"),
    path("users/<int:pk>/approve/", ApproveStaffAPIView.as_view(), name="accounts-approve-user"),
    path("users/<int:pk>/role/", UserRoleUpdateAPIView.as_view(), name="accounts-update-role"),
]
