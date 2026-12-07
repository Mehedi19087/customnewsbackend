from pathlib import Path

from django.conf import settings
from rest_framework import serializers

from .models import Ad, Article, ArticleView, Category, District


def validate_uploaded_image(image):
    if image is None:
        return image

    ext = Path(image.name).suffix.lower().lstrip(".")
    allowed = getattr(settings, "ALLOWED_IMAGE_EXTENSIONS", {"jpg", "jpeg", "png", "webp"})
    if ext not in allowed:
        raise serializers.ValidationError(
            f"Unsupported image format '.{ext}'. Allowed: {', '.join(sorted(allowed))}."
        )

    max_mb = getattr(settings, "MAX_UPLOAD_IMAGE_MB", 5)
    max_bytes = max_mb * 1024 * 1024
    if image.size > max_bytes:
        raise serializers.ValidationError(f"Image size must not exceed {max_mb} MB.")

    return image


# --- Category ---

class CategoryInputSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100)
    slug = serializers.SlugField(max_length=120, allow_unicode=True, required=False, allow_blank=True)
    serial = serializers.IntegerField(min_value=0, required=False, allow_null=True)


class CategoryUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100, required=False)
    slug = serializers.SlugField(max_length=120, allow_unicode=True, required=False)
    serial = serializers.IntegerField(min_value=0, required=False, allow_null=True)


class CategoryResponseSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    name = serializers.CharField(read_only=True)
    slug = serializers.CharField(read_only=True)
    serial = serializers.IntegerField(read_only=True, allow_null=True)
    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)


# --- District ---

class DistrictResponseSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    name = serializers.CharField(read_only=True)
    slug = serializers.CharField(read_only=True)


# --- Editorial Member ---

class EditorialMemberInputSerializer(serializers.Serializer):
    role = serializers.CharField(max_length=120)
    name = serializers.CharField(max_length=180)
    title = serializers.CharField(max_length=240, required=False, allow_blank=True, default="")
    extra = serializers.CharField(max_length=240, required=False, allow_blank=True, default="")
    org = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")
    featured = serializers.BooleanField(required=False, default=False)
    serial = serializers.IntegerField(min_value=0, required=False, default=1)


class EditorialMemberUpdateSerializer(serializers.Serializer):
    role = serializers.CharField(max_length=120, required=False)
    name = serializers.CharField(max_length=180, required=False)
    title = serializers.CharField(max_length=240, required=False, allow_blank=True)
    extra = serializers.CharField(max_length=240, required=False, allow_blank=True)
    org = serializers.CharField(max_length=200, required=False, allow_blank=True)
    featured = serializers.BooleanField(required=False)
    serial = serializers.IntegerField(min_value=0, required=False)


class EditorialMemberResponseSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    role = serializers.CharField(read_only=True)
    name = serializers.CharField(read_only=True)
    title = serializers.CharField(read_only=True)
    extra = serializers.CharField(read_only=True)
    org = serializers.CharField(read_only=True)
    featured = serializers.BooleanField(read_only=True)
    serial = serializers.IntegerField(read_only=True)
    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)


# --- Article ---

class ArticleCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255)
    slug = serializers.SlugField(max_length=255, allow_unicode=True, required=False, allow_blank=True)
    content = serializers.CharField()
    category_id = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(), source="category"
    )
    district_ids = serializers.PrimaryKeyRelatedField(
        queryset=District.objects.all(), many=True, required=False, source="districts"
    )
    author_label = serializers.ChoiceField(
        choices=Article.AuthorLabel.choices, required=False, allow_blank=True, default=""
    )
    featured_image = serializers.ImageField(required=False, allow_null=True)
    is_breaking = serializers.BooleanField(required=False, default=False)
    status = serializers.ChoiceField(
        choices=[Article.Status.DRAFT, Article.Status.PUBLISHED],
        required=False,
        default=Article.Status.DRAFT,
    )

    def validate_featured_image(self, value):
        return validate_uploaded_image(value)


class ArticleUpdateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255, required=False)
    slug = serializers.SlugField(max_length=255, allow_unicode=True, required=False)
    content = serializers.CharField(required=False)
    category_id = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(), source="category", required=False
    )
    district_ids = serializers.PrimaryKeyRelatedField(
        queryset=District.objects.all(), many=True, required=False, source="districts"
    )
    author_label = serializers.ChoiceField(
        choices=Article.AuthorLabel.choices, required=False, allow_blank=True
    )
    featured_image = serializers.ImageField(required=False, allow_null=True)
    is_breaking = serializers.BooleanField(required=False)

    def validate_featured_image(self, value):
        return validate_uploaded_image(value)


class ArticleRejectSerializer(serializers.Serializer):
    rejection_feedback = serializers.CharField(max_length=1000, required=False, allow_blank=True, default="")


class ArticleResponseSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    title = serializers.CharField(read_only=True)
    slug = serializers.CharField(read_only=True)
    content = serializers.CharField(read_only=True)
    category = CategoryResponseSerializer(read_only=True)
    author_id = serializers.IntegerField(read_only=True)
    author_email = serializers.EmailField(source="author.email", read_only=True)
    author_name = serializers.SerializerMethodField()
    author_label = serializers.CharField(read_only=True)
    author_label_display = serializers.CharField(source="get_author_label_display", read_only=True)
    districts = DistrictResponseSerializer(many=True, read_only=True)
    status = serializers.CharField(read_only=True)
    rejection_feedback = serializers.CharField(read_only=True)
    featured_image = serializers.SerializerMethodField()
    is_breaking = serializers.BooleanField(read_only=True)
    published_at = serializers.DateTimeField(read_only=True, allow_null=True)
    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)

    def get_author_name(self, obj) -> str:
        full_name = f"{obj.author.first_name} {obj.author.last_name}".strip()
        return full_name or obj.author.email

    def get_featured_image(self, obj) -> str | None:
        if not obj.featured_image:
            return None
        request = self.context.get("request")
        url = obj.featured_image.url
        return request.build_absolute_uri(url) if request else url


# --- Article View ---

class TrackArticleViewSerializer(serializers.Serializer):
    referrer = serializers.ChoiceField(
        choices=ArticleView.Referrer.choices,
        required=False,
        default=ArticleView.Referrer.DIRECT,
    )
    referrer_url = serializers.URLField(max_length=500, required=False, allow_blank=True, default="")


# --- Ad ---

class AdCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")
    slot = serializers.ChoiceField(choices=Ad.Slot.choices)
    image = serializers.ImageField()
    target_url = serializers.URLField()
    start_date = serializers.DateField(required=False)
    end_date = serializers.DateField()
    is_active = serializers.BooleanField(required=False, default=True)

    def validate_image(self, value):
        return validate_uploaded_image(value)

    def validate(self, attrs):
        start_date = attrs.get("start_date")
        end_date = attrs.get("end_date")
        if start_date and end_date and end_date < start_date:
            raise serializers.ValidationError({"end_date": "End date must be on or after start date."})
        return attrs


class AdUpdateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200, required=False, allow_blank=True)
    slot = serializers.ChoiceField(choices=Ad.Slot.choices, required=False)
    image = serializers.ImageField(required=False)
    target_url = serializers.URLField(required=False)
    start_date = serializers.DateField(required=False)
    end_date = serializers.DateField(required=False)
    is_active = serializers.BooleanField(required=False)

    def validate_image(self, value):
        return validate_uploaded_image(value)


class AdResponseSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    title = serializers.CharField(read_only=True)
    slot = serializers.CharField(read_only=True)
    image = serializers.SerializerMethodField()
    target_url = serializers.URLField(read_only=True)
    start_date = serializers.DateField(read_only=True)
    end_date = serializers.DateField(read_only=True)
    is_active = serializers.BooleanField(read_only=True)
    is_running = serializers.BooleanField(read_only=True)
    impressions = serializers.IntegerField(read_only=True)
    clicks = serializers.IntegerField(read_only=True)
    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)

    def get_image(self, obj) -> str | None:
        if not obj.image:
            return None
        request = self.context.get("request")
        url = obj.image.url
        return request.build_absolute_uri(url) if request else url
