from django.conf import settings
from django.db import models
from django.utils import timezone


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True, allow_unicode=True)
    serial = models.PositiveIntegerField(null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = [models.F("serial").asc(nulls_last=True), "name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name


class District(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True, allow_unicode=True)

    class Meta:
        ordering = ("name",)

    def __str__(self):
        return self.name


class EditorialMember(models.Model):
    role = models.CharField(max_length=120)
    name = models.CharField(max_length=180)
    title = models.CharField(max_length=240, blank=True, default="")
    extra = models.CharField(max_length=240, blank=True, default="")
    org = models.CharField(max_length=200, blank=True, default="")
    featured = models.BooleanField(default=False)
    serial = models.PositiveIntegerField(default=1, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("serial", "id")

    def __str__(self):
        return f"{self.role}: {self.name}"


class Article(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PENDING = "PENDING", "Pending Approval"
        PUBLISHED = "PUBLISHED", "Published"
        REJECTED = "REJECTED", "Rejected"

    class AuthorLabel(models.TextChoices):
        REPORTER = "REPORTER", "নিজস্ব প্রতিবেদক"
        EDITOR = "EDITOR", "সম্পাদক"

    title = models.CharField(max_length=255)
    slug = models.SlugField(max_length=255, unique=True, allow_unicode=True)
    content = models.TextField()
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="articles",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="articles",
    )
    author_label = models.CharField(
        max_length=20,
        choices=AuthorLabel.choices,
        blank=True,
        default="",
    )
    districts = models.ManyToManyField(District, blank=True, related_name="articles")
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    rejection_feedback = models.TextField(blank=True, default="")
    featured_image = models.ImageField(
        upload_to="articles/%Y/%m/",
        blank=True,
        null=True,
    )
    external_id = models.CharField(
        max_length=120,
        unique=True,
        null=True,
        blank=True,
        db_index=True,
    )
    is_breaking = models.BooleanField(default=False)
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-published_at", "-created_at")
        indexes = [
            models.Index(fields=("status", "published_at")),
            models.Index(fields=("category", "status")),
            models.Index(fields=("author", "status")),
            models.Index(fields=("is_breaking", "status")),
        ]

    def save(self, *args, **kwargs):
        if self.status == self.Status.PUBLISHED and not self.published_at:
            self.published_at = timezone.now()
        if not self.author_label and self.author_id:
            role = getattr(self.author, "role", "") or ""
            if role in ("EDITOR", "EIC", "OWNER"):
                self.author_label = self.AuthorLabel.EDITOR
            else:
                self.author_label = self.AuthorLabel.REPORTER
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class Ad(models.Model):
    class Slot(models.TextChoices):
        BANNER_TOP = "BANNER_TOP", "Top Banner"
        SIDEBAR = "SIDEBAR", "Sidebar"
        IN_ARTICLE = "IN_ARTICLE", "In-Article Banner"
        HOME_IN_FEED = "HOME_IN_FEED", "Homepage In-Feed"
        HOME_BOTTOM = "HOME_BOTTOM", "Homepage Bottom"

    title = models.CharField(max_length=200, blank=True, default="")
    slot = models.CharField(max_length=20, choices=Slot.choices)
    image = models.ImageField(upload_to="ads/%Y/%m/")
    target_url = models.URLField()
    start_date = models.DateField(default=timezone.localdate)
    end_date = models.DateField()
    is_active = models.BooleanField(default=True)
    impressions = models.PositiveIntegerField(default=0)
    clicks = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("slot", "-created_at")
        indexes = [
            models.Index(fields=("slot", "is_active", "start_date", "end_date")),
        ]

    @property
    def is_running(self) -> bool:
        today = timezone.localdate()
        return self.is_active and self.start_date <= today <= self.end_date

    def __str__(self):
        return f"{self.title or 'Ad'} - {self.slot}"


class ArticleView(models.Model):
    class Referrer(models.TextChoices):
        DIRECT = "DIRECT", "Direct"
        FACEBOOK = "FACEBOOK", "Facebook"
        GOOGLE = "GOOGLE", "Google"
        OTHER = "OTHER", "Other"

    article = models.ForeignKey(
        Article,
        on_delete=models.CASCADE,
        related_name="views",
    )
    viewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="article_views",
    )
    referrer = models.CharField(
        max_length=20,
        choices=Referrer.choices,
        default=Referrer.DIRECT,
    )
    referrer_url = models.URLField(max_length=500, blank=True, default="")
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True, default="")
    viewed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-viewed_at",)
        indexes = [
            models.Index(fields=("article", "viewed_at")),
            models.Index(fields=("referrer", "viewed_at")),
        ]

    def __str__(self):
        return f"{self.article_id} - {self.viewed_at}"


class UploadedMedia(models.Model):
    image = models.ImageField(upload_to="uploads/%Y/%m/")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return f"Media #{self.pk}"
