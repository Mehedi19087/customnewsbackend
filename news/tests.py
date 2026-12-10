import io
import shutil
import tempfile
from datetime import timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User

from .models import Ad, Article, Category, District

TEMP_MEDIA_ROOT = tempfile.mkdtemp()


def _make_test_image(name="test.png", fmt="PNG"):
    buffer = io.BytesIO()
    img = Image.new("RGB", (64, 64), color=(20, 120, 220))
    img.save(buffer, format=fmt)
    buffer.seek(0)
    return SimpleUploadedFile(name, buffer.read(), content_type=f"image/{fmt.lower()}")


@override_settings(MEDIA_ROOT=TEMP_MEDIA_ROOT)
class NewsAPITest(APITestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA_ROOT, ignore_errors=True)

    def setUp(self):
        self.owner = User.objects.create_superuser(
            email="owner@news.test",
            password="StrongPassword123!",
        )
        self.editor = User.objects.create_user(
            email="editor@news.test",
            password="StrongPassword123!",
            role=User.Role.EDITOR,
        )
        self.reporter = User.objects.create_user(
            email="reporter@news.test",
            password="StrongPassword123!",
            role=User.Role.REPORTER,
        )
        self.reader = User.objects.create_user(
            email="reader@news.test",
            password="StrongPassword123!",
            role=User.Role.READER,
        )
        self.category = Category.objects.create(name="National", slug="national", serial=1)
        self.district = District.objects.create(name="Dhaka", slug="dhaka")

    def test_category_crud_permissions(self):
        url = reverse("news-category-list-create")

        # Public can list
        self.assertEqual(self.client.get(url).status_code, status.HTTP_200_OK)

        # Reporter cannot create category
        self.client.force_authenticate(user=self.reporter)
        res = self.client.post(url, {"name": "Sports"}, format="json")
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

        # Editor can create category (with auto slug)
        self.client.force_authenticate(user=self.editor)
        res = self.client.post(url, {"name": "Sports", "serial": 2}, format="json")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data["data"]["slug"], "sports")

        # Duplicate name returns 400
        dup = self.client.post(url, {"name": "Sports"}, format="json")
        self.assertEqual(dup.status_code, status.HTTP_400_BAD_REQUEST)

    def test_article_full_workflow_and_image_upload(self):
        create_url = reverse("news-article-list-create")

        # Reporter cannot publish directly
        self.client.force_authenticate(user=self.reporter)
        direct_pub = self.client.post(
            create_url,
            {
                "title": "Direct Publish Attempt",
                "content": "Body text",
                "category_id": self.category.id,
                "status": Article.Status.PUBLISHED,
            },
            format="json",
        )
        self.assertEqual(direct_pub.status_code, status.HTTP_403_FORBIDDEN)

        # Reporter creates draft with uploaded image
        res = self.client.post(
            create_url,
            {
                "title": "New Bridge Opens in Dhaka",
                "content": "Full news story content.",
                "category_id": self.category.id,
                "district_ids": [self.district.id],
                "featured_image": _make_test_image("bridge.png"),
            },
            format="multipart",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        slug = res.data["data"]["slug"]
        self.assertEqual(res.data["data"]["status"], Article.Status.DRAFT)
        self.assertIsNotNone(res.data["data"]["featured_image"])

        # Public cannot see draft article
        self.client.force_authenticate(user=None)
        self.assertEqual(
            self.client.get(reverse("news-article-detail", args=[slug])).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # Reporter submits draft -> PENDING
        self.client.force_authenticate(user=self.reporter)
        sub_res = self.client.post(reverse("news-article-submit", args=[slug]))
        self.assertEqual(sub_res.status_code, status.HTTP_200_OK)
        self.assertEqual(sub_res.data["data"]["status"], Article.Status.PENDING)

        # Editor rejects with feedback -> REJECTED
        self.client.force_authenticate(user=self.editor)
        rej_res = self.client.post(
            reverse("news-article-reject", args=[slug]),
            {"rejection_feedback": "Add official quote."},
            format="json",
        )
        self.assertEqual(rej_res.status_code, status.HTTP_200_OK)
        self.assertEqual(rej_res.data["data"]["status"], Article.Status.REJECTED)

        # Reporter edits rejected article and resubmits
        self.client.force_authenticate(user=self.reporter)
        patch_res = self.client.patch(
            reverse("news-article-detail", args=[slug]),
            {"content": "Updated content with official quote."},
            format="json",
        )
        self.assertEqual(patch_res.status_code, status.HTTP_200_OK)
        self.client.post(reverse("news-article-submit", args=[slug]))

        # Editor approves -> PUBLISHED
        self.client.force_authenticate(user=self.editor)
        app_res = self.client.post(reverse("news-article-approve", args=[slug]))
        self.assertEqual(app_res.status_code, status.HTTP_200_OK)
        self.assertEqual(app_res.data["data"]["status"], Article.Status.PUBLISHED)
        self.assertIsNotNone(app_res.data["data"]["published_at"])

        # Public can read published article and track view
        self.client.force_authenticate(user=None)
        pub_res = self.client.get(reverse("news-article-detail", args=[slug]))
        self.assertEqual(pub_res.status_code, status.HTTP_200_OK)

        view_res = self.client.post(
            reverse("news-article-view", args=[slug]),
            {"referrer": "FACEBOOK"},
            format="json",
        )
        self.assertEqual(view_res.status_code, status.HTTP_201_CREATED)

        # Editor checks analytics
        self.client.force_authenticate(user=self.editor)
        overview = self.client.get(reverse("news-analytics-overview"))
        self.assertEqual(overview.status_code, status.HTTP_200_OK)
        self.assertEqual(overview.data["data"]["views_in_period"], 1)

    def test_ad_lifecycle_and_counters(self):
        self.client.force_authenticate(user=self.editor)
        today = timezone.localdate()
        res = self.client.post(
            reverse("news-ad-list-create"),
            {
                "title": "Top Sponsor",
                "slot": Ad.Slot.BANNER_TOP,
                "image": _make_test_image("banner.jpg", fmt="JPEG"),
                "target_url": "https://example.com",
                "start_date": str(today),
                "end_date": str(today + timedelta(days=7)),
            },
            format="multipart",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        ad_id = res.data["data"]["id"]

        # Public lists active ads and records impression + click
        self.client.force_authenticate(user=None)
        list_res = self.client.get(reverse("news-ad-list-create"))
        self.assertEqual(list_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(list_res.data["data"]), 1)

        imp_res = self.client.post(reverse("news-ad-impression", args=[ad_id]))
        self.assertEqual(imp_res.data["impressions"], 1)

        clk_res = self.client.post(reverse("news-ad-click", args=[ad_id]))
        self.assertEqual(clk_res.data["clicks"], 1)

    def test_editorial_board_and_districts(self):
        self.assertEqual(
            self.client.get(reverse("news-district-list")).status_code,
            status.HTTP_200_OK,
        )

        self.client.force_authenticate(user=self.editor)
        res = self.client.post(
            reverse("news-editorial-list-create"),
            {"role": "Chief Editor", "name": "Mr. Karim", "featured": True},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data["data"]["name"], "Mr. Karim")


@override_settings(
    MEDIA_ROOT=TEMP_MEDIA_ROOT,
    GUARDIAN_API_TOKEN="test-guardian-secret-token",
    FRONTEND_SITE_URL="https://www.padmanews24.com",
)
class GuardianAPIAdapterTest(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_superuser(
            email="owner@guardian.test",
            password="StrongPassword123!",
        )
        self.category = Category.objects.create(name="বাংলাদেশ", slug="bangladesh", serial=1)
        self.auth_headers = {"HTTP_AUTHORIZATION": "Bearer test-guardian-secret-token"}

    def test_guardian_full_publish_flow(self):
        # 1. Missing token rejected
        unauth = self.client.get("/api/guardian/v1/me")
        self.assertEqual(unauth.status_code, status.HTTP_403_FORBIDDEN)

        # 2. /me returns required scopes
        me_res = self.client.get("/api/guardian/v1/me", **self.auth_headers)
        self.assertEqual(me_res.status_code, status.HTTP_200_OK)
        self.assertTrue(me_res.data["success"])
        self.assertTrue(
            {"news.read", "news.write", "categories.read", "media.write"}.issubset(
                set(me_res.data["data"]["scopes"])
            )
        )

        # 3. /categories?page=1 returns Guardian pagination contract
        cat_res = self.client.get("/api/guardian/v1/categories?page=1", **self.auth_headers)
        self.assertEqual(cat_res.status_code, status.HTTP_200_OK)
        self.assertEqual(cat_res.data["pagination"], {"page": 1, "last_page": 1})
        self.assertEqual(cat_res.data["data"][0]["status"], "active")

        # 4. /media uploads image and returns integer id
        media_res = self.client.post(
            "/api/guardian/v1/media",
            {"image": _make_test_image("rss.png")},
            format="multipart",
            **self.auth_headers,
        )
        self.assertEqual(media_res.status_code, status.HTTP_201_CREATED)
        media_id = media_res.data["data"]["id"]
        self.assertIsInstance(media_id, int)

        # 5. POST /news creates published article with media and external_id
        payload = {
            "title": "অটোমেটিক আরএসএস সংবাদ",
            "content": "<p>মূল সংবাদ টেক্সট।</p>",
            "category_ids": [self.category.id],
            "status": "published",
            "external_id": "tenant-5-article-99",
            "media_id": media_id,
        }
        create_res = self.client.post(
            "/api/guardian/v1/news", payload, format="json", **self.auth_headers
        )
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        news_id = create_res.data["data"]["id"]

        # 6. Retry POST /news with same external_id updates instead of duplicating
        retry_res = self.client.post(
            "/api/guardian/v1/news",
            {**payload, "title": "আপডেটেড আরএসএস সংবাদ"},
            format="json",
            **self.auth_headers,
        )
        self.assertEqual(retry_res.status_code, status.HTTP_200_OK)
        self.assertEqual(retry_res.data["data"]["id"], news_id)
        self.assertEqual(Article.objects.filter(external_id="tenant-5-article-99").count(), 1)

        # 7. GET /news/<id> confirms published status, image, and public_url
        get_res = self.client.get(f"/api/guardian/v1/news/{news_id}", **self.auth_headers)
        self.assertEqual(get_res.status_code, status.HTTP_200_OK)
        item = get_res.data["data"]
        self.assertEqual(item["status"], "published")
        self.assertTrue(item["featured_image_url"])
        self.assertIn("/r/", item["public_url"])

        # 8. /r/<slug> redirects to frontend article URL
        redir = self.client.get(f"/r/{item['slug']}")
        self.assertEqual(redir.status_code, status.HTTP_302_FOUND)
        self.assertTrue(redir["Location"].startswith("https://www.padmanews24.com/news/"))
