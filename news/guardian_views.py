import hmac
import math
from pathlib import Path
from urllib.parse import quote

from django.conf import settings
from django.core.files.base import ContentFile
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User

from .models import Article, Category, UploadedMedia
from .services import _generate_unique_slug

GUARDIAN_SCOPES = ["news.read", "news.write", "categories.read", "media.write"]
GUARDIAN_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp", "gif"}
GUARDIAN_MAX_IMAGE_BYTES = 10 * 1024 * 1024


class HasGuardianAPIToken(BasePermission):
    """Validates the static Bearer token configured in GUARDIAN_API_TOKEN."""

    def has_permission(self, request, view):
        expected = getattr(settings, "GUARDIAN_API_TOKEN", "") or ""
        if not expected:
            raise AuthenticationFailed("Guardian API token is not configured.")

        auth_header = request.META.get("HTTP_AUTHORIZATION", "")
        if not auth_header.startswith("Bearer "):
            raise AuthenticationFailed("Missing Bearer token.")

        provided = auth_header[7:].strip()
        if not provided or not hmac.compare_digest(provided, expected):
            raise AuthenticationFailed("Invalid API token.")
        return True


def _get_api_author() -> User:
    author = (
        User.objects.filter(
            role__in=[User.Role.OWNER, User.Role.EDITOR_IN_CHIEF, User.Role.EDITOR],
            is_active=True,
        )
        .order_by("id")
        .first()
    )
    if not author:
        author = User.objects.filter(is_active=True).order_by("id").first()
    if not author:
        raise ValidationError({"detail": "Create an active Owner/Editor user first."})
    return author


def _serialize_guardian_article(request, article: Article) -> dict:
    image_url = ""
    if article.featured_image:
        image_url = request.build_absolute_uri(article.featured_image.url)

    public_url = request.build_absolute_uri(f"/r/{quote(article.slug, safe='')}")
    return {
        "id": article.id,
        "title": article.title,
        "slug": article.slug,
        "content": article.content,
        "status": article.status.lower(),
        "public_url": public_url,
        "featured_image_url": image_url,
    }


def _map_status(raw_status: str | None) -> str:
    value = str(raw_status or "published").strip().upper()
    valid = {choice[0] for choice in Article.Status.choices}
    return value if value in valid else Article.Status.PUBLISHED


def _attach_media_to_article(article: Article, media_id) -> None:
    if not media_id:
        return
    media = get_object_or_404(UploadedMedia, pk=media_id)
    if not media.image:
        return
    media.image.open("rb")
    try:
        content = media.image.read()
    finally:
        media.image.close()
    filename = Path(media.image.name).name
    article.featured_image.save(filename, ContentFile(content), save=False)


class GuardianMeAPIView(APIView):
    authentication_classes = []
    permission_classes = [HasGuardianAPIToken]

    def get(self, request):
        author = _get_api_author()
        return Response(
            {
                "success": True,
                "data": {
                    "id": author.id,
                    "email": author.email,
                    "scopes": GUARDIAN_SCOPES,
                },
            },
            status=status.HTTP_200_OK,
        )


class GuardianCategoriesAPIView(APIView):
    authentication_classes = []
    permission_classes = [HasGuardianAPIToken]

    def get(self, request):
        try:
            page = max(1, int(request.query_params.get("page", 1)))
        except (TypeError, ValueError):
            page = 1

        page_size = 50
        qs = Category.objects.all()
        total = qs.count()
        last_page = max(1, math.ceil(total / page_size))
        if page > last_page:
            return Response(
                {"success": False, "detail": "Page out of range."},
                status=status.HTTP_404_NOT_FOUND,
            )

        start = (page - 1) * page_size
        rows = [
            {
                "id": cat.id,
                "name": cat.name,
                "slug": cat.slug,
                "parent_id": None,
                "status": "active",
            }
            for cat in qs[start : start + page_size]
        ]
        return Response(
            {
                "success": True,
                "data": rows,
                "pagination": {"page": page, "last_page": last_page},
            },
            status=status.HTTP_200_OK,
        )


class GuardianMediaAPIView(APIView):
    authentication_classes = []
    permission_classes = [HasGuardianAPIToken]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        image = request.FILES.get("image")
        if image is None:
            return Response(
                {"success": False, "detail": "Image file is required under field 'image'."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        ext = Path(image.name).suffix.lower().lstrip(".")
        if ext not in GUARDIAN_IMAGE_EXTENSIONS:
            return Response(
                {"success": False, "detail": f"Unsupported image extension '.{ext}'."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if image.size > GUARDIAN_MAX_IMAGE_BYTES:
            return Response(
                {"success": False, "detail": "Image size must not exceed 10 MB."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        media = UploadedMedia.objects.create(image=image)
        return Response(
            {
                "success": True,
                "data": {
                    "id": media.id,
                    "url": request.build_absolute_uri(media.image.url),
                },
            },
            status=status.HTTP_201_CREATED,
        )


class GuardianNewsListCreateAPIView(APIView):
    authentication_classes = []
    permission_classes = [HasGuardianAPIToken]
    parser_classes = [JSONParser]

    def post(self, request):
        data = request.data if isinstance(request.data, dict) else {}
        title = str(data.get("title") or "").strip()[:255]
        content = str(data.get("content") or "").strip()
        category_ids = data.get("category_ids") or []
        external_id = str(data.get("external_id") or "").strip()[:120] or None
        media_id = data.get("media_id")
        target_status = _map_status(data.get("status"))

        if not title or not content:
            return Response(
                {"success": False, "detail": "Both title and content are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not isinstance(category_ids, list) or not category_ids:
            return Response(
                {"success": False, "detail": "category_ids must be a non-empty list."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        category = get_object_or_404(Category, pk=category_ids[0])
        author = _get_api_author()

        existing = (
            Article.objects.filter(external_id=external_id).first()
            if external_id
            else None
        )
        if existing:
            existing.title = title
            existing.content = content
            existing.category = category
            existing.status = target_status
            if target_status == Article.Status.PUBLISHED and not existing.published_at:
                existing.published_at = timezone.now()
            if media_id:
                _attach_media_to_article(existing, media_id)
            existing.save()
            return Response(
                {"success": True, "data": _serialize_guardian_article(request, existing)},
                status=status.HTTP_200_OK,
            )

        slug = _generate_unique_slug(Article, title)
        article = Article(
            title=title,
            slug=slug,
            content=content,
            category=category,
            author=author,
            author_label=Article.AuthorLabel.EDITOR,
            status=target_status,
            external_id=external_id,
            published_at=timezone.now() if target_status == Article.Status.PUBLISHED else None,
        )
        if media_id:
            _attach_media_to_article(article, media_id)
        article.save()

        return Response(
            {"success": True, "data": _serialize_guardian_article(request, article)},
            status=status.HTTP_201_CREATED,
        )


class GuardianNewsDetailAPIView(APIView):
    authentication_classes = []
    permission_classes = [HasGuardianAPIToken]
    parser_classes = [JSONParser]

    def get(self, request, pk):
        article = get_object_or_404(Article, pk=pk)
        return Response(
            {"success": True, "data": _serialize_guardian_article(request, article)},
            status=status.HTTP_200_OK,
        )

    def patch(self, request, pk):
        article = get_object_or_404(Article, pk=pk)
        data = request.data if isinstance(request.data, dict) else {}

        if "title" in data and str(data["title"]).strip():
            article.title = str(data["title"]).strip()[:255]
        if "content" in data and str(data["content"]).strip():
            article.content = str(data["content"]).strip()
        if "category_ids" in data and isinstance(data["category_ids"], list) and data["category_ids"]:
            article.category = get_object_or_404(Category, pk=data["category_ids"][0])
        if "status" in data:
            article.status = _map_status(data["status"])
            if article.status == Article.Status.PUBLISHED and not article.published_at:
                article.published_at = timezone.now()
        if data.get("media_id"):
            _attach_media_to_article(article, data["media_id"])

        article.save()
        return Response(
            {"success": True, "data": _serialize_guardian_article(request, article)},
            status=status.HTTP_200_OK,
        )
