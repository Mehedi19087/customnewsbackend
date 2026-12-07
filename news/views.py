from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import EDITOR_AND_ABOVE_ROLES, IsEditorOrAbove, IsNewsStaff

from .models import Ad, Article, Category, District, EditorialMember
from .serializers import (
    AdCreateSerializer,
    AdResponseSerializer,
    AdUpdateSerializer,
    ArticleCreateSerializer,
    ArticleRejectSerializer,
    ArticleResponseSerializer,
    ArticleUpdateSerializer,
    CategoryInputSerializer,
    CategoryResponseSerializer,
    CategoryUpdateSerializer,
    DistrictResponseSerializer,
    EditorialMemberInputSerializer,
    EditorialMemberResponseSerializer,
    EditorialMemberUpdateSerializer,
    TrackArticleViewSerializer,
)
from .services import (
    approve_article,
    create_ad,
    create_article,
    create_category,
    create_editorial_member,
    delete_ad,
    delete_article,
    delete_category,
    delete_editorial_member,
    get_analytics_articles,
    get_analytics_categories,
    get_analytics_overview,
    get_analytics_referrers,
    get_analytics_reporters,
    increment_ad_click,
    increment_ad_impression,
    recall_article,
    reject_article,
    submit_article,
    track_article_view,
    update_ad,
    update_article,
    update_category,
    update_editorial_member,
)


def _get_client_ip(request) -> str | None:
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


# --- Categories ---

class CategoryListCreateAPIView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [IsEditorOrAbove()]
        return [AllowAny()]

    def get(self, request):
        categories = Category.objects.all()
        return Response(
            {"data": CategoryResponseSerializer(categories, many=True).data},
            status=status.HTTP_200_OK,
        )

    def post(self, request):
        serializer = CategoryInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        category = create_category(serializer.validated_data)
        return Response(
            {
                "message": "Category created successfully.",
                "data": CategoryResponseSerializer(category).data,
            },
            status=status.HTTP_201_CREATED,
        )


class CategoryDetailAPIView(APIView):
    def get_permissions(self):
        if self.request.method in ("PATCH", "DELETE"):
            return [IsEditorOrAbove()]
        return [AllowAny()]

    def get(self, request, slug):
        category = get_object_or_404(Category, slug=slug)
        return Response(
            {"data": CategoryResponseSerializer(category).data},
            status=status.HTTP_200_OK,
        )

    def patch(self, request, slug):
        serializer = CategoryUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        category = update_category(slug, serializer.validated_data)
        return Response(
            {
                "message": "Category updated successfully.",
                "data": CategoryResponseSerializer(category).data,
            },
            status=status.HTTP_200_OK,
        )

    def delete(self, request, slug):
        delete_category(slug)
        return Response(status=status.HTTP_204_NO_CONTENT)


# --- Districts ---

class DistrictListAPIView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        districts = District.objects.all()
        return Response(
            {"data": DistrictResponseSerializer(districts, many=True).data},
            status=status.HTTP_200_OK,
        )


# --- Editorial Board ---

class EditorialMemberListCreateAPIView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [IsEditorOrAbove()]
        return [AllowAny()]

    def get(self, request):
        members = EditorialMember.objects.all()
        return Response(
            {"data": EditorialMemberResponseSerializer(members, many=True).data},
            status=status.HTTP_200_OK,
        )

    def post(self, request):
        serializer = EditorialMemberInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        member = create_editorial_member(serializer.validated_data)
        return Response(
            {
                "message": "Editorial member created successfully.",
                "data": EditorialMemberResponseSerializer(member).data,
            },
            status=status.HTTP_201_CREATED,
        )


class EditorialMemberDetailAPIView(APIView):
    def get_permissions(self):
        if self.request.method in ("PATCH", "DELETE"):
            return [IsEditorOrAbove()]
        return [AllowAny()]

    def get(self, request, pk):
        member = get_object_or_404(EditorialMember, pk=pk)
        return Response(
            {"data": EditorialMemberResponseSerializer(member).data},
            status=status.HTTP_200_OK,
        )

    def patch(self, request, pk):
        serializer = EditorialMemberUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        member = update_editorial_member(pk, serializer.validated_data)
        return Response(
            {
                "message": "Editorial member updated successfully.",
                "data": EditorialMemberResponseSerializer(member).data,
            },
            status=status.HTTP_200_OK,
        )

    def delete(self, request, pk):
        delete_editorial_member(pk)
        return Response(status=status.HTTP_204_NO_CONTENT)


# --- Articles ---

class ArticleListCreateAPIView(APIView):
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsNewsStaff()]
        return [AllowAny()]

    def get(self, request):
        queryset = (
            Article.objects.filter(status=Article.Status.PUBLISHED)
            .select_related("category", "author")
            .prefetch_related("districts")
        )

        category_slug = request.query_params.get("category")
        if category_slug:
            queryset = queryset.filter(category__slug=category_slug)

        district_slug = request.query_params.get("district")
        if district_slug:
            queryset = queryset.filter(districts__slug=district_slug)

        is_breaking = request.query_params.get("is_breaking")
        if is_breaking in ("1", "true", "True"):
            queryset = queryset.filter(is_breaking=True)

        search = request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(title__icontains=search) | Q(content__icontains=search)
            )

        paginator = PageNumberPagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = ArticleResponseSerializer(page, many=True, context={"request": request})
        return paginator.get_paginated_response(serializer.data)

    def post(self, request):
        serializer = ArticleCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        article = create_article(request.user, serializer.validated_data)
        return Response(
            {
                "message": "Article created successfully.",
                "data": ArticleResponseSerializer(article, context={"request": request}).data,
            },
            status=status.HTTP_201_CREATED,
        )


class ArticleDetailAPIView(APIView):
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_permissions(self):
        if self.request.method in ("PATCH", "DELETE"):
            return [IsNewsStaff()]
        return [AllowAny()]

    def get(self, request, slug):
        queryset = Article.objects.select_related("category", "author").prefetch_related("districts")
        article = get_object_or_404(queryset, slug=slug)

        if article.status != Article.Status.PUBLISHED:
            user = request.user
            is_editor = user.is_authenticated and user.role in EDITOR_AND_ABOVE_ROLES
            is_owner = user.is_authenticated and article.author_id == user.id
            if not (is_editor or is_owner):
                return Response(
                    {"detail": "Not found."},
                    status=status.HTTP_404_NOT_FOUND,
                )

        return Response(
            {"data": ArticleResponseSerializer(article, context={"request": request}).data},
            status=status.HTTP_200_OK,
        )

    def patch(self, request, slug):
        serializer = ArticleUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        article = update_article(slug, request.user, serializer.validated_data)
        return Response(
            {
                "message": "Article updated successfully.",
                "data": ArticleResponseSerializer(article, context={"request": request}).data,
            },
            status=status.HTTP_200_OK,
        )

    def delete(self, request, slug):
        delete_article(slug, request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class EditorArticleListAPIView(APIView):
    permission_classes = [IsNewsStaff]

    def get(self, request):
        queryset = Article.objects.select_related("category", "author").prefetch_related("districts")
        if request.user.role not in EDITOR_AND_ABOVE_ROLES:
            queryset = queryset.filter(author=request.user)

        status_filter = request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)

        category_slug = request.query_params.get("category")
        if category_slug:
            queryset = queryset.filter(category__slug=category_slug)

        paginator = PageNumberPagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = ArticleResponseSerializer(page, many=True, context={"request": request})
        return paginator.get_paginated_response(serializer.data)


class SubmitArticleAPIView(APIView):
    permission_classes = [IsNewsStaff]

    def post(self, request, slug):
        article = submit_article(slug, request.user)
        return Response(
            {
                "message": "Article submitted for approval.",
                "data": ArticleResponseSerializer(article, context={"request": request}).data,
            },
            status=status.HTTP_200_OK,
        )


class ApproveArticleAPIView(APIView):
    permission_classes = [IsEditorOrAbove]

    def post(self, request, slug):
        article = approve_article(slug)
        return Response(
            {
                "message": "Article approved and published.",
                "data": ArticleResponseSerializer(article, context={"request": request}).data,
            },
            status=status.HTTP_200_OK,
        )


class RejectArticleAPIView(APIView):
    permission_classes = [IsEditorOrAbove]

    def post(self, request, slug):
        serializer = ArticleRejectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        article = reject_article(slug, serializer.validated_data.get("rejection_feedback", ""))
        return Response(
            {
                "message": "Article rejected.",
                "data": ArticleResponseSerializer(article, context={"request": request}).data,
            },
            status=status.HTTP_200_OK,
        )


class RecallArticleAPIView(APIView):
    permission_classes = [IsNewsStaff]

    def post(self, request, slug):
        article = recall_article(slug, request.user)
        return Response(
            {
                "message": "Article recalled to draft.",
                "data": ArticleResponseSerializer(article, context={"request": request}).data,
            },
            status=status.HTTP_200_OK,
        )


class TrackArticleViewAPIView(APIView):
    permission_classes = [AllowAny]

    def post(self, request, slug):
        serializer = TrackArticleViewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        track_article_view(
            slug=slug,
            validated_data=serializer.validated_data,
            viewer=request.user,
            ip_address=_get_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response({"message": "View recorded."}, status=status.HTTP_201_CREATED)


# --- Ads ---

class AdListCreateAPIView(APIView):
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsEditorOrAbove()]
        return [AllowAny()]

    def get(self, request):
        queryset = Ad.objects.all()
        slot = request.query_params.get("slot")
        if slot:
            queryset = queryset.filter(slot=slot)

        include_all = request.query_params.get("all") in ("1", "true", "True")
        is_editor = request.user.is_authenticated and request.user.role in EDITOR_AND_ABOVE_ROLES
        if not (include_all and is_editor):
            today = timezone.localdate()
            queryset = queryset.filter(is_active=True, start_date__lte=today, end_date__gte=today)

        return Response(
            {"data": AdResponseSerializer(queryset, many=True, context={"request": request}).data},
            status=status.HTTP_200_OK,
        )

    def post(self, request):
        serializer = AdCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ad = create_ad(serializer.validated_data)
        return Response(
            {
                "message": "Ad created successfully.",
                "data": AdResponseSerializer(ad, context={"request": request}).data,
            },
            status=status.HTTP_201_CREATED,
        )


class AdDetailAPIView(APIView):
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_permissions(self):
        if self.request.method in ("PATCH", "DELETE"):
            return [IsEditorOrAbove()]
        return [AllowAny()]

    def get(self, request, pk):
        ad = get_object_or_404(Ad, pk=pk)
        return Response(
            {"data": AdResponseSerializer(ad, context={"request": request}).data},
            status=status.HTTP_200_OK,
        )

    def patch(self, request, pk):
        serializer = AdUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ad = update_ad(pk, serializer.validated_data)
        return Response(
            {
                "message": "Ad updated successfully.",
                "data": AdResponseSerializer(ad, context={"request": request}).data,
            },
            status=status.HTTP_200_OK,
        )

    def delete(self, request, pk):
        delete_ad(pk)
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdImpressionAPIView(APIView):
    permission_classes = [AllowAny]

    def post(self, request, pk):
        ad = increment_ad_impression(pk)
        return Response({"impressions": ad.impressions}, status=status.HTTP_200_OK)


class AdClickAPIView(APIView):
    permission_classes = [AllowAny]

    def post(self, request, pk):
        ad = increment_ad_click(pk)
        return Response({"clicks": ad.clicks}, status=status.HTTP_200_OK)


# --- Analytics ---

class AnalyticsOverviewAPIView(APIView):
    permission_classes = [IsEditorOrAbove]

    def get(self, request):
        data = get_analytics_overview(request.query_params.get("days"))
        return Response({"data": data}, status=status.HTTP_200_OK)


class AnalyticsArticlesAPIView(APIView):
    permission_classes = [IsEditorOrAbove]

    def get(self, request):
        data = get_analytics_articles(request.query_params.get("days"))
        return Response({"data": data}, status=status.HTTP_200_OK)


class AnalyticsCategoriesAPIView(APIView):
    permission_classes = [IsEditorOrAbove]

    def get(self, request):
        data = get_analytics_categories(request.query_params.get("days"))
        return Response({"data": data}, status=status.HTTP_200_OK)


class AnalyticsReportersAPIView(APIView):
    permission_classes = [IsEditorOrAbove]

    def get(self, request):
        data = get_analytics_reporters(request.query_params.get("days"))
        return Response({"data": data}, status=status.HTTP_200_OK)


class AnalyticsReferrersAPIView(APIView):
    permission_classes = [IsEditorOrAbove]

    def get(self, request):
        data = get_analytics_referrers(request.query_params.get("days"))
        return Response({"data": data}, status=status.HTTP_200_OK)
