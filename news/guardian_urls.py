from django.urls import path

from .guardian_views import (
    GuardianCategoriesAPIView,
    GuardianMeAPIView,
    GuardianMediaAPIView,
    GuardianNewsDetailAPIView,
    GuardianNewsListCreateAPIView,
)

# Exact paths without trailing slash (required by newspaper custom_api NoRedirect client)
urlpatterns = [
    path("me", GuardianMeAPIView.as_view(), name="guardian-me"),
    path("categories", GuardianCategoriesAPIView.as_view(), name="guardian-categories"),
    path("media", GuardianMediaAPIView.as_view(), name="guardian-media"),
    path("news", GuardianNewsListCreateAPIView.as_view(), name="guardian-news-create"),
    path("news/<int:pk>", GuardianNewsDetailAPIView.as_view(), name="guardian-news-detail"),
]
