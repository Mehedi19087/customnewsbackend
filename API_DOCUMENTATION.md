# Padma News 24 — Backend API Documentation

Use this guide to connect the frontend web app to the live Django REST API.

---

## 1. Base URLs and General Rules

| Item | Value |
| --- | --- |
| **API Base URL** | `https://api.padmanews24.com` |
| **Health Check** | `GET https://api.padmanews24.com/api/health/` |
| **Django Admin** | `https://api.padmanews24.com/admin/` |
| **Allowed Frontend Origins (CORS)** | `https://www.padmanews24.com`, `https://padmanews24.com` |
| **Auth Header** | `Authorization: Bearer <access_token>` |
| **Pagination** | Default 20 items per page (`?page=1`, `?page=2`) |

### Image Upload Rules
- Send `multipart/form-data` when uploading images (`featured_image` for articles, `image` for ads).
- Allowed formats: `jpg`, `jpeg`, `png`, `webp`.
- Maximum file size: `5 MB`.
- The API returns full absolute image URLs (for example: `https://api.padmanews24.com/media/articles/2026/12/photo.jpg`).

---

## 2. User Roles

| Role Value | Description |
| --- | --- |
| `OWNER` | Full access. Manages users, roles, categories, articles, ads, and analytics. |
| `EIC` | Editor-in-Chief. Manages users, categories, articles, ads, and analytics. |
| `EDITOR` | Publishes, approves, or rejects articles. Manages categories, ads, editorial board, and analytics. |
| `REPORTER` | Creates and edits own `DRAFT` or `REJECTED` articles. Submits articles for approval. |
| `READER` | Standard registered reader account. |

---

## 3. Accounts & Auth Endpoints (`/api/accounts/`)

| Method | Endpoint | Access | Purpose |
| --- | --- | --- | --- |
| `POST` | `/api/accounts/signup/` | Public | Register a new `READER` account |
| `POST` | `/api/accounts/staff/signup/` | Public | Register a `REPORTER` or `EDITOR` (waits for approval) |
| `POST` | `/api/accounts/login/` | Public | Log in and get JWT `access` and `refresh` tokens |
| `POST` | `/api/accounts/token/refresh/` | Public | Get a new `access` token using `refresh` token |
| `GET` | `/api/accounts/me/` | Authenticated | Get logged-in user profile |
| `GET` | `/api/accounts/users/` | `OWNER`, `EIC` | List users (optional `?role=REPORTER`, paginated) |
| `GET` | `/api/accounts/users/pending/` | `OWNER`, `EIC` | List staff waiting for approval |
| `POST` | `/api/accounts/users/<id>/approve/` | `OWNER`, `EIC` | Approve a pending staff user |
| `PATCH` | `/api/accounts/users/<id>/role/` | `OWNER`, `EIC` | Update user `role` and optional `area` |

### Login Example
**Request:** `POST /api/accounts/login/`
```json
{
  "email": "user@example.com",
  "password": "your-password"
}
```

**Response (`200 OK`):**
```json
{
  "access": "<jwt_access_token>",
  "refresh": "<jwt_refresh_token>",
  "user": {
    "id": 1,
    "email": "user@example.com",
    "first_name": "",
    "last_name": "",
    "role": "OWNER",
    "area": null,
    "is_active": true,
    "is_pending_approval": false,
    "created_at": "2026-12-07T18:42:34.617600+06:00"
  }
}
```

### Refresh Token Example
**Request:** `POST /api/accounts/token/refresh/`
```json
{
  "refresh": "<jwt_refresh_token>"
}
```
**Response (`200 OK`):**
```json
{
  "access": "<new_jwt_access_token>",
  "refresh": "<new_jwt_refresh_token>"
}
```

### Staff Signup Payload
**Request:** `POST /api/accounts/staff/signup/`
```json
{
  "email": "reporter@example.com",
  "password": "StrongPassword123!",
  "first_name": "Rahim",
  "last_name": "Ahmed",
  "role": "REPORTER",
  "area": "Dhaka"
}
```

---

## 4. Categories, Districts & Editorial Board (`/api/news/`)

### Categories
| Method | Endpoint | Access | Body / Notes |
| --- | --- | --- | --- |
| `GET` | `/api/news/categories/` | Public | Returns `{ "data": [ ... ] }` ordered by `serial`, `name` |
| `POST` | `/api/news/categories/` | `EDITOR`+ | `{ "name": "National", "slug": "national", "serial": 1 }` (`slug` optional) |
| `GET` | `/api/news/categories/<slug>/` | Public | Get single category |
| `PATCH` | `/api/news/categories/<slug>/` | `EDITOR`+ | Update `name`, `slug`, or `serial` |
| `DELETE` | `/api/news/categories/<slug>/` | `EDITOR`+ | Delete category (fails if articles exist in it) |

### Districts
| Method | Endpoint | Access | Notes |
| --- | --- | --- | --- |
| `GET` | `/api/news/districts/` | Public | Returns `{ "data": [ { "id", "name", "slug" } ] }` |

### Editorial Board
| Method | Endpoint | Access | Body / Notes |
| --- | --- | --- | --- |
| `GET` | `/api/news/editorial-board/` | Public | Returns `{ "data": [ ... ] }` ordered by `serial` |
| `POST` | `/api/news/editorial-board/` | `EDITOR`+ | `{ "role", "name", "title", "extra", "org", "featured", "serial" }` |
| `GET` | `/api/news/editorial-board/<id>/` | Public | Get single member |
| `PATCH` | `/api/news/editorial-board/<id>/` | `EDITOR`+ | Partial update |
| `DELETE` | `/api/news/editorial-board/<id>/` | `EDITOR`+ | Delete member |

---

## 5. Articles & Editorial Workflow (`/api/news/`)

### Article Status Flow
- `DRAFT` -> Reporter submits -> `PENDING`
- `PENDING` -> Editor approves -> `PUBLISHED`
- `PENDING` -> Editor rejects -> `REJECTED` (with `rejection_feedback`)
- `REJECTED` / `PENDING` / `PUBLISHED` -> Recall -> `DRAFT`
- `EDITOR`, `EIC`, and `OWNER` can also create an article directly with `"status": "PUBLISHED"`.

### Public & Staff Article Endpoints

| Method | Endpoint | Access | Notes |
| --- | --- | --- | --- |
| `GET` | `/api/news/articles/` | Public | Paginated list of `PUBLISHED` articles |
| `POST` | `/api/news/articles/` | News Staff | Create article (`multipart/form-data` or JSON) |
| `GET` | `/api/news/articles/<slug>/` | Public* | Public sees `PUBLISHED`; author/editors can also see drafts |
| `PATCH` | `/api/news/articles/<slug>/` | News Staff | Update article (`multipart/form-data` or JSON) |
| `DELETE` | `/api/news/articles/<slug>/` | News Staff | Reporter can delete own `DRAFT`; `EDITOR`+ can delete any |
| `GET` | `/api/news/editor/articles/` | News Staff | Dashboard list. Filters: `?status=PENDING&category=<slug>&page=1` |
| `POST` | `/api/news/articles/<slug>/submit/` | News Staff | Move `DRAFT`/`REJECTED` to `PENDING` |
| `POST` | `/api/news/articles/<slug>/approve/` | `EDITOR`+ | Publish article (`PUBLISHED`) |
| `POST` | `/api/news/articles/<slug>/reject/` | `EDITOR`+ | Reject with `{ "rejection_feedback": "Reason..." }` |
| `POST` | `/api/news/articles/<slug>/recall/` | News Staff | Return article to `DRAFT` |
| `POST` | `/api/news/articles/<slug>/view/` | Public | Record article view (`{ "referrer": "DIRECT" }`) |

### Query Filters for `GET /api/news/articles/`
- `?category=<category_slug>`
- `?district=<district_slug>`
- `?is_breaking=true`
- `?search=<keyword>` (searches `title` and `content`)
- `?page=<number>`

### Create Article Fields (`POST /api/news/articles/`)
Send as `multipart/form-data` when uploading `featured_image`:

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| `title` | string | Yes | Max 255 chars |
| `slug` | string | No | Auto-generated if omitted (supports Bangla & English) |
| `content` | string | Yes | Full article text / HTML |
| `category_id` | integer | Yes | Category ID |
| `district_ids` | integer[] | No | List of District IDs |
| `author_label` | string | No | `"REPORTER"` or `"EDITOR"` (auto-set if omitted) |
| `featured_image` | file | No | `jpg`, `jpeg`, `png`, `webp` (max 5 MB) |
| `is_breaking` | boolean | No | Default `false` |
| `status` | string | No | `"DRAFT"` (default) or `"PUBLISHED"` (`EDITOR`+ only) |

### Article Response Object
```json
{
  "id": 10,
  "title": "New Bridge Opens in Dhaka",
  "slug": "new-bridge-opens-in-dhaka",
  "content": "Full news story content...",
  "category": {
    "id": 1,
    "name": "National",
    "slug": "national",
    "serial": 1,
    "created_at": "2026-12-07T18:00:00+06:00",
    "updated_at": "2026-12-07T18:00:00+06:00"
  },
  "author_id": 1,
  "author_email": "padmaadmin@gmail.com",
  "author_name": "padmaadmin@gmail.com",
  "author_label": "EDITOR",
  "author_label_display": "সম্পাদক",
  "districts": [
    { "id": 1, "name": "Dhaka", "slug": "dhaka" }
  ],
  "status": "PUBLISHED",
  "rejection_feedback": "",
  "featured_image": "https://api.padmanews24.com/media/articles/2026/12/bridge.jpg",
  "is_breaking": false,
  "published_at": "2026-12-07T18:30:00+06:00",
  "created_at": "2026-12-07T18:25:00+06:00",
  "updated_at": "2026-12-07T18:30:00+06:00"
}
```

### Track Article View (`POST /api/news/articles/<slug>/view/`)
- `referrer` choices: `DIRECT`, `FACEBOOK`, `GOOGLE`, `OTHER`
```json
{
  "referrer": "FACEBOOK",
  "referrer_url": "https://facebook.com/..."
}
```

---

## 6. Ads Endpoints (`/api/news/ads/`)

**Slot choices**: `BANNER_TOP`, `SIDEBAR`, `IN_ARTICLE`, `HOME_IN_FEED`, `HOME_BOTTOM`

| Method | Endpoint | Access | Notes |
| --- | --- | --- | --- |
| `GET` | `/api/news/ads/` | Public | Returns active running ads. Filters: `?slot=SIDEBAR` (`?all=true` for `EDITOR`+) |
| `POST` | `/api/news/ads/` | `EDITOR`+ | `multipart/form-data`: `title`, `slot`, `image`, `target_url`, `start_date`, `end_date`, `is_active` |
| `GET` | `/api/news/ads/<id>/` | Public | Get single ad |
| `PATCH` | `/api/news/ads/<id>/` | `EDITOR`+ | Update ad |
| `DELETE` | `/api/news/ads/<id>/` | `EDITOR`+ | Delete ad |
| `POST` | `/api/news/ads/<id>/impression/` | Public | Increments `impressions` by 1 |
| `POST` | `/api/news/ads/<id>/click/` | Public | Increments `clicks` by 1 |

---

## 7. Analytics Endpoints (`/api/news/analytics/`)

All analytics endpoints require `EDITOR`, `EIC`, or `OWNER`.
Pass optional `?days=30` (range `1` to `365`).

| Method | Endpoint | Returns |
| --- | --- | --- |
| `GET` | `/api/news/analytics/overview/` | Article counts by status, total views in period, category count, active ad count |
| `GET` | `/api/news/analytics/articles/` | Top 20 published articles by views |
| `GET` | `/api/news/analytics/categories/` | Published article count and views per category |
| `GET` | `/api/news/analytics/reporters/` | Published article count and views per staff member |
| `GET` | `/api/news/analytics/referrers/` | View counts grouped by `DIRECT`, `FACEBOOK`, `GOOGLE`, `OTHER` |

---

## 8. Quick Frontend Integration Examples (JavaScript / Next.js)

### Fetch Published Articles
```js
const API_BASE = "https://api.padmanews24.com";

export async function getArticles({ category, page = 1 } = {}) {
  const params = new URLSearchParams({ page: String(page) });
  if (category) params.set("category", category);

  const res = await fetch(`${API_BASE}/api/news/articles/?${params}`);
  if (!res.ok) throw new Error("Failed to load articles");
  return res.json(); // { count, next, previous, results: [...] }
}
```

### Create Article with Featured Image
```js
export async function createArticle(token, payload) {
  const form = new FormData();
  form.append("title", payload.title);
  form.append("content", payload.content);
  form.append("category_id", String(payload.categoryId));
  form.append("is_breaking", String(Boolean(payload.isBreaking)));
  if (payload.status) form.append("status", payload.status);
  if (payload.imageFile) form.append("featured_image", payload.imageFile);

  const res = await fetch(`${API_BASE}/api/news/articles/`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${token}`,
    },
    body: form,
  });
  return res.json();
}
```
