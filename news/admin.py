from django.contrib import admin

from .models import Ad, Article, ArticleView, Category, District, EditorialMember, UploadedMedia


@admin.register(UploadedMedia)
class UploadedMediaAdmin(admin.ModelAdmin):
    list_display = ("id", "image", "created_at")


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "serial", "created_at")
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(District)
class DistrictAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(EditorialMember)
class EditorialMemberAdmin(admin.ModelAdmin):
    list_display = ("name", "role", "org", "featured", "serial")
    list_filter = ("featured",)
    search_fields = ("name", "role", "org")


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "author", "status", "is_breaking", "published_at")
    list_filter = ("status", "is_breaking", "category")
    search_fields = ("title", "slug", "content")
    raw_id_fields = ("author",)
    filter_horizontal = ("districts",)


@admin.register(Ad)
class AdAdmin(admin.ModelAdmin):
    list_display = ("title", "slot", "is_active", "start_date", "end_date", "impressions", "clicks")
    list_filter = ("slot", "is_active")
    search_fields = ("title", "target_url")


@admin.register(ArticleView)
class ArticleViewAdmin(admin.ModelAdmin):
    list_display = ("article", "referrer", "ip_address", "viewed_at")
    list_filter = ("referrer",)
    raw_id_fields = ("article", "viewer")
