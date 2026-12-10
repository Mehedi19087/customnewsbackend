from urllib.parse import quote

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import HttpResponseRedirect, JsonResponse
from django.urls import include, path


def health_check(request):
    return JsonResponse({"status": "ok"})


def article_frontend_redirect(request, slug):
    target = f"{settings.FRONTEND_SITE_URL}/news/{quote(slug, safe='')}"
    return HttpResponseRedirect(target)


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health_check, name="health-check"),
    path("api/accounts/", include("accounts.urls")),
    path("api/news/", include("news.urls")),
    path("api/guardian/v1/", include("news.guardian_urls")),
    path("r/<str:slug>", article_frontend_redirect, name="article-frontend-redirect"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
