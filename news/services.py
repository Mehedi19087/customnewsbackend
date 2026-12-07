from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import Count, F, ProtectedError, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.text import slugify
from rest_framework.exceptions import PermissionDenied, ValidationError

from accounts.models import User
from accounts.permissions import EDITOR_AND_ABOVE_ROLES

from .models import Ad, Article, ArticleView, Category, EditorialMember


def _generate_unique_slug(model_cls, source_text: str, explicit_slug: str = "", exclude_pk=None) -> str:
    base = slugify(explicit_slug or source_text, allow_unicode=True)
    if not base:
        base = "item"

    max_len = model_cls._meta.get_field("slug").max_length
    base = base[:max_len]

    candidate = base
    counter = 2
    qs = model_cls.objects.all()
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)

    while qs.filter(slug=candidate).exists():
        suffix = f"-{counter}"
        candidate = f"{base[: max_len - len(suffix)]}{suffix}"
        counter += 1
    return candidate


# --- Category Services ---

def create_category(validated_data: dict) -> Category:
    slug = validated_data.get("slug") or _generate_unique_slug(Category, validated_data["name"])
    try:
        return Category.objects.create(
            name=validated_data["name"],
            slug=slug,
            serial=validated_data.get("serial"),
        )
    except IntegrityError as exc:
        msg = str(exc).lower()
        if "name" in msg:
            raise ValidationError({"name": "A category with this name already exists."})
        if "slug" in msg:
            raise ValidationError({"slug": "A category with this slug already exists."})
        raise ValidationError({"non_field_errors": ["Could not create category."]})


def update_category(slug: str, validated_data: dict) -> Category:
    category = get_object_or_404(Category, slug=slug)
    for field in ("name", "slug", "serial"):
        if field in validated_data:
            setattr(category, field, validated_data[field])
    try:
        category.save()
        return category
    except IntegrityError as exc:
        msg = str(exc).lower()
        if "name" in msg:
            raise ValidationError({"name": "A category with this name already exists."})
        if "slug" in msg:
            raise ValidationError({"slug": "A category with this slug already exists."})
        raise ValidationError({"non_field_errors": ["Could not update category."]})


def delete_category(slug: str) -> None:
    category = get_object_or_404(Category, slug=slug)
    try:
        category.delete()
    except ProtectedError:
        raise ValidationError(
            {"detail": "Cannot delete category because articles still belong to it."}
        )


# --- Editorial Member Services ---

def create_editorial_member(validated_data: dict) -> EditorialMember:
    return EditorialMember.objects.create(**validated_data)


def update_editorial_member(member_id: int, validated_data: dict) -> EditorialMember:
    member = get_object_or_404(EditorialMember, pk=member_id)
    for field, value in validated_data.items():
        setattr(member, field, value)
    member.save()
    return member


def delete_editorial_member(member_id: int) -> None:
    member = get_object_or_404(EditorialMember, pk=member_id)
    member.delete()


# --- Article Services ---

def create_article(actor: User, validated_data: dict) -> Article:
    districts = validated_data.pop("districts", [])
    requested_status = validated_data.pop("status", Article.Status.DRAFT)

    if requested_status == Article.Status.PUBLISHED and actor.role not in EDITOR_AND_ABOVE_ROLES:
        raise PermissionDenied("Only Editor, Editor-in-Chief, or Owner can publish directly.")

    explicit_slug = validated_data.pop("slug", "")
    slug = explicit_slug or _generate_unique_slug(Article, validated_data["title"])

    try:
        with transaction.atomic():
            article = Article.objects.create(
                author=actor,
                slug=slug,
                status=requested_status,
                published_at=timezone.now() if requested_status == Article.Status.PUBLISHED else None,
                **validated_data,
            )
            if districts:
                article.districts.set(districts)
        return article
    except IntegrityError as exc:
        if "slug" in str(exc).lower():
            raise ValidationError({"slug": "An article with this slug already exists."})
        raise ValidationError({"non_field_errors": ["Could not create article."]})


def update_article(slug: str, actor: User, validated_data: dict) -> Article:
    article = get_object_or_404(Article.objects.select_related("category", "author"), slug=slug)

    if actor.role not in EDITOR_AND_ABOVE_ROLES:
        if article.author_id != actor.id:
            raise PermissionDenied("You can only edit your own articles.")
        if article.status not in (Article.Status.DRAFT, Article.Status.REJECTED):
            raise PermissionDenied("Reporters can only edit draft or rejected articles.")

    districts = validated_data.pop("districts", None)
    for field, value in validated_data.items():
        setattr(article, field, value)

    try:
        with transaction.atomic():
            article.save()
            if districts is not None:
                article.districts.set(districts)
        return article
    except IntegrityError as exc:
        if "slug" in str(exc).lower():
            raise ValidationError({"slug": "An article with this slug already exists."})
        raise ValidationError({"non_field_errors": ["Could not update article."]})


def delete_article(slug: str, actor: User) -> None:
    article = get_object_or_404(Article, slug=slug)
    if actor.role not in EDITOR_AND_ABOVE_ROLES:
        if article.author_id != actor.id or article.status != Article.Status.DRAFT:
            raise PermissionDenied("You can only delete your own draft articles.")
    article.delete()


def submit_article(slug: str, actor: User) -> Article:
    article = get_object_or_404(Article, slug=slug)
    if actor.role not in EDITOR_AND_ABOVE_ROLES and article.author_id != actor.id:
        raise PermissionDenied("You can only submit your own articles.")
    if article.status not in (Article.Status.DRAFT, Article.Status.REJECTED):
        raise ValidationError({"status": "Only draft or rejected articles can be submitted."})

    article.status = Article.Status.PENDING
    article.rejection_feedback = ""
    article.save(update_fields=["status", "rejection_feedback", "updated_at"])
    return article


def approve_article(slug: str) -> Article:
    article = get_object_or_404(Article, slug=slug)
    if article.status not in (Article.Status.DRAFT, Article.Status.PENDING):
        raise ValidationError({"status": "Only draft or pending articles can be approved."})

    article.status = Article.Status.PUBLISHED
    article.rejection_feedback = ""
    if not article.published_at:
        article.published_at = timezone.now()
    article.save(update_fields=["status", "rejection_feedback", "published_at", "updated_at"])
    return article


def reject_article(slug: str, feedback: str = "") -> Article:
    article = get_object_or_404(Article, slug=slug)
    if article.status != Article.Status.PENDING:
        raise ValidationError({"status": "Only pending articles can be rejected."})

    article.status = Article.Status.REJECTED
    article.rejection_feedback = feedback
    article.save(update_fields=["status", "rejection_feedback", "updated_at"])
    return article


def recall_article(slug: str, actor: User) -> Article:
    article = get_object_or_404(Article, slug=slug)
    if actor.role not in EDITOR_AND_ABOVE_ROLES:
        if article.author_id != actor.id:
            raise PermissionDenied("You can only recall your own articles.")
        if article.status not in (Article.Status.PENDING, Article.Status.REJECTED):
            raise PermissionDenied("Reporters can only recall pending or rejected articles.")

    article.status = Article.Status.DRAFT
    article.save(update_fields=["status", "updated_at"])
    return article


# --- Article View Tracking ---

def track_article_view(slug: str, validated_data: dict, viewer=None, ip_address=None, user_agent="") -> ArticleView:
    article = get_object_or_404(Article, slug=slug, status=Article.Status.PUBLISHED)
    user = viewer if (viewer and viewer.is_authenticated) else None
    return ArticleView.objects.create(
        article=article,
        viewer=user,
        referrer=validated_data.get("referrer", ArticleView.Referrer.DIRECT),
        referrer_url=validated_data.get("referrer_url", ""),
        ip_address=ip_address,
        user_agent=(user_agent or "")[:500],
    )


# --- Ad Services ---

def create_ad(validated_data: dict) -> Ad:
    return Ad.objects.create(**validated_data)


def update_ad(ad_id: int, validated_data: dict) -> Ad:
    ad = get_object_or_404(Ad, pk=ad_id)
    for field, value in validated_data.items():
        setattr(ad, field, value)
    if ad.end_date < ad.start_date:
        raise ValidationError({"end_date": "End date must be on or after start date."})
    ad.save()
    return ad


def delete_ad(ad_id: int) -> None:
    ad = get_object_or_404(Ad, pk=ad_id)
    ad.delete()


def increment_ad_impression(ad_id: int) -> Ad:
    ad = get_object_or_404(Ad, pk=ad_id)
    Ad.objects.filter(pk=ad.pk).update(impressions=F("impressions") + 1)
    ad.refresh_from_db(fields=["impressions"])
    return ad


def increment_ad_click(ad_id: int) -> Ad:
    ad = get_object_or_404(Ad, pk=ad_id)
    Ad.objects.filter(pk=ad.pk).update(clicks=F("clicks") + 1)
    ad.refresh_from_db(fields=["clicks"])
    return ad


# --- Analytics Services ---

def _parse_days(days_param) -> int:
    try:
        days = int(days_param)
        return max(1, min(days, 365))
    except (TypeError, ValueError):
        return 30


def get_analytics_overview(days_param=30) -> dict:
    days = _parse_days(days_param)
    since = timezone.now() - timedelta(days=days)
    article_counts = Article.objects.aggregate(
        total=Count("id"),
        published=Count("id", filter=Q(status=Article.Status.PUBLISHED)),
        pending=Count("id", filter=Q(status=Article.Status.PENDING)),
        draft=Count("id", filter=Q(status=Article.Status.DRAFT)),
        rejected=Count("id", filter=Q(status=Article.Status.REJECTED)),
    )
    total_views = ArticleView.objects.filter(viewed_at__gte=since).count()
    return {
        "days": days,
        "articles": article_counts,
        "views_in_period": total_views,
        "categories_count": Category.objects.count(),
        "active_ads_count": Ad.objects.filter(is_active=True).count(),
    }


def get_analytics_articles(days_param=30, limit: int = 20) -> list[dict]:
    days = _parse_days(days_param)
    since = timezone.now() - timedelta(days=days)
    rows = (
        Article.objects.filter(status=Article.Status.PUBLISHED)
        .annotate(view_count=Count("views", filter=Q(views__viewed_at__gte=since)))
        .select_related("category", "author")
        .order_by("-view_count", "-published_at")[:limit]
    )
    return [
        {
            "id": a.id,
            "title": a.title,
            "slug": a.slug,
            "category": a.category.name,
            "author_email": a.author.email,
            "published_at": a.published_at,
            "views": a.view_count,
        }
        for a in rows
    ]


def get_analytics_categories(days_param=30) -> list[dict]:
    days = _parse_days(days_param)
    since = timezone.now() - timedelta(days=days)
    rows = Category.objects.annotate(
        published_articles=Count(
            "articles", filter=Q(articles__status=Article.Status.PUBLISHED), distinct=True
        ),
        views=Count("articles__views", filter=Q(articles__views__viewed_at__gte=since)),
    ).order_by("-views", "name")
    return [
        {
            "id": c.id,
            "name": c.name,
            "slug": c.slug,
            "published_articles": c.published_articles,
            "views": c.views,
        }
        for c in rows
    ]


def get_analytics_reporters(days_param=30) -> list[dict]:
    days = _parse_days(days_param)
    since = timezone.now() - timedelta(days=days)
    rows = (
        User.objects.filter(role__in=[User.Role.REPORTER, User.Role.EDITOR, User.Role.EDITOR_IN_CHIEF, User.Role.OWNER])
        .annotate(
            published_articles=Count(
                "articles", filter=Q(articles__status=Article.Status.PUBLISHED), distinct=True
            ),
            views=Count("articles__views", filter=Q(articles__views__viewed_at__gte=since)),
        )
        .order_by("-views", "-published_articles")
    )
    return [
        {
            "id": u.id,
            "email": u.email,
            "name": f"{u.first_name} {u.last_name}".strip() or u.email,
            "role": u.role,
            "published_articles": u.published_articles,
            "views": u.views,
        }
        for u in rows
    ]


def get_analytics_referrers(days_param=30) -> list[dict]:
    days = _parse_days(days_param)
    since = timezone.now() - timedelta(days=days)
    rows = (
        ArticleView.objects.filter(viewed_at__gte=since)
        .values("referrer")
        .annotate(views=Count("id"))
        .order_by("-views")
    )
    return list(rows)
