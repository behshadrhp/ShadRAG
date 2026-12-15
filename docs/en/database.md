# Database

ShadRAG uses two separate storage systems:

1. **SQLite3 relational database** through Django's ORM, configured as `django.db.backends.sqlite3` at `BASE_DIR / "db.sqlite3"`. It stores business records, authentication data, conversations, messages, and agent logs.
2. **ChromaDB vector store** persisted under `./chromadb/`, used only for the RAG knowledge base (`shadrag` collection). It stores text chunks and embeddings, not relational business records.

This document describes both, based on `orders/models.py`, `support/models.py`, the migration files, `orders/admin.py`, `support/admin.py`, fixtures, and read-only inspection of the shipped SQLite/Chroma files. It intentionally does not reproduce customer rows or personal data.

## Relational Schema Overview

Django's built-in tables (created by standard migrations) include:

- `auth_user`, `auth_group`, `auth_permission`, `auth_user_groups`, `auth_user_user_permissions`
- `django_content_type`, `django_migrations`, `django_session`, `django_admin_log`
- `sqlite_sequence`

Application models:

- `orders`: `Product`, `Order`, `RefoundRequest`, `Tracking`
- `support`: `Conversation`, `Message`, `AgentLog`

Primary keys are Django's automatic `BigAutoField` (SQLite tables show integer primary keys). There are no custom `Meta` options (no explicit ordering, indexes, unique constraints, or database constraints) on any application model. Foreign keys are the only relationships; `on_delete` is `CASCADE` everywhere.

```mermaid
erDiagram
    USER ||--o{ ORDER : "places"
    PRODUCT ||--o{ ORDER : "optional product reference"
    ORDER ||--o{ REFOUNDREQUEST : "has"
    USER ||--o{ REFOUNDREQUEST : "requested by"
    ORDER ||--o{ TRACKING : "has"
    USER ||--o{ CONVERSATION : "starts"
    ORDER ||--o{ CONVERSATION : "concerns"
    CONVERSATION ||--o{ MESSAGE : "contains"
    CONVERSATION ||--o{ AGENTLOG : "logs"

    USER {
        int id PK
        string username
        string password
        bool is_staff
        bool is_superuser
    }
    PRODUCT {
        int id PK
        string name
        text description
        decimal price
        string category
        bool in_stock
        datetime created_at
        datetime updated_at
    }
    ORDER {
        int id PK
        int user_id FK
        int product_id FK "nullable"
        string product_name
        decimal amount
        string status
        string tracking_number
        text delivery
        string carrier
        datetime created_at
        datetime updated_at
    }
    REFOUNDREQUEST {
        int id PK
        int user_id FK
        int order_id FK
        text description
        string status
        datetime created_at
        datetime updated_at
    }
    TRACKING {
        int id PK
        int order_id FK
        string status
        text location
        text delay_reason
        datetime estimated_delivery
        datetime created_at
        datetime updated_at
    }
    CONVERSATION {
        int id PK
        int user_id FK
        int order_id FK
        datetime created_at
        datetime updated_at
    }
    MESSAGE {
        int id PK
        int conversation_id FK
        string role
        text content
        datetime created_at
        datetime updated_at
    }
    AGENTLOG {
        int id PK
        int conversation_id FK
        string event_type
        text message
        datetime created_at
        datetime updated_at
    }
```

The `USER` entity represents Django's configured default user model (`django.contrib.auth.models.User` via `get_user_model()`), not a custom user model. Auth table details are Django-standard.

## Orders App Models (`orders/models.py`)

### `Product`

| Field | Django field | Constraints/options | Notes |
|---|---|---|---|
| `id` | `BigAutoField` (auto primary key) | primary key, not null | Django default. |
| `name` | `CharField(max_length=255)` | required | Returned by `__str__`. |
| `description` | `TextField(null=True, blank=True)` | nullable/blank | Optional text. |
| `price` | `DecimalField(max_digits=10, decimal_places=2)` | required | Decimal price; not exposed by any agent tool. |
| `category` | `CharField(max_length=255)` | required | Free-text category; fixture values localized in FA fixture. |
| `in_stock` | `BooleanField(default=True)` | required, default `True` | Editable inline in admin. |
| `created_at` | `DateTimeField(auto_now_add=True)` | set on creation | Read-only in admin. |
| `updated_at` | `DateTimeField(auto_now=True)` | set on save | Read-only in admin. |

`__str__` returns `self.name`. No `Meta`, ordering, or unique constraints. There is no product-detail agent tool; product data appears on `Order` through the denormalized `Order.product_name` and through the product FAQ PDF in RAG.

### `OrderStatusType` and `Order`

`OrderStatusType(models.TextChoices)`:

| Value | Label |
|---|---|
| `"pending"` | `"Pending"` |
| `"dispatched"` | `"Dispatched"` |
| `"delivered"` | `"Delivered"` |
| `"cancelled"` | `"Cancelled"` |

| Field | Django field | Constraints/options | Notes |
|---|---|---|---|
| `id` | auto primary key | — | — |
| `user` | `ForeignKey(User, on_delete=CASCADE, related_name="orders")` | required | Owner relation. Agent tools filter orders by `user_id`. |
| `product` | `ForeignKey(Product, null=True, blank=True, related_name="orders", on_delete=CASCADE)` | nullable/blank | Deleting a product cascades to orders. Fixtures include product FKs. |
| `product_name` | `CharField(max_length=255)` | required | Denormalized product name; this is what order views/tools show. May duplicate or differ from `product.name`; fixtures have duplicate product names across orders. |
| `amount` | `DecimalField(max_digits=10, decimal_places=2)` | required | Returned as `str(order.amount)` by tool. |
| `status` | `CharField(max_length=25, choices=OrderStatusType.choices, default=OrderStatusType.PENDING)` | required, default pending | Raw value returned by tool; display label used in UI/admin. |
| `tracking_number` | `CharField(max_length=100, default=unique_truck_number_string)` | required, default callable | Default generates `TRK<YY><MM><6 digits>`; **not unique** at model/DB level despite the generator's name. Fixture values are distinct. |
| `delivery` | `TextField(null=True, blank=True)` | nullable/blank | Delivery address text; tool returns it as `delivery_address`. |
| `carrier` | `CharField(max_length=255, null=True, blank=True)` | nullable/blank | Carrier name. |
| `created_at` | `DateTimeField(auto_now_add=True)` | — | Used for `ordered_on` and delivery-age calculations. |
| `updated_at` | `DateTimeField(auto_now=True)` | — | — |

`__str__` returns `self.product_name`. Related names: `user.orders`, `product.orders`, plus reverse relations from refunds, trackings, conversations (`refound_requests`, `trackings`, `conversations`).

### `RefoundRequestStatusType` and `RefoundRequest`

The model is intentionally spelled `RefoundRequest` (with "ou") in the source, migration, admin, and DB table `orders_refoundrequest`. Do not rename without migrations and code updates; documentation elsewhere sometimes refers to it as a refund request in prose.

`RefoundRequestStatusType(models.TextChoices)`:

| Value | Label |
|---|---|
| `"pending"` | `"Pending"` |
| `"approved"` | `"Approved"` |
| `"delivered"` | `"Delivered"` |
| `"denied"` | `"Denied"` |
| `"cancelled"` | `"Cancelled"` |

Note `"delivered"` is a valid status choice for a refund request in this schema; it is not limited to order statuses.

| Field | Django field | Constraints/options | Notes |
|---|---|---|---|
| `id` | auto primary key | — | — |
| `user` | `ForeignKey(User, on_delete=CASCADE, related_name="refound_requests")` | required | Intended requester; **not enforced to equal `order.user`**. |
| `order` | `ForeignKey(Order, on_delete=CASCADE, related_name="refound_requests")` | required | Related order. |
| `description` | `TextField(null=True, blank=True)` | nullable/blank | Free-text request description. |
| `status` | `CharField(max_length=25, choices=RefoundRequestStatusType.choices, default=RefoundRequestStatusType.PENDING)` | required, default pending | Fixtures include all five statuses. |
| `created_at` | `DateTimeField(auto_now_add=True)` | — | Used for `requested_on` and 90-day risk window. |
| `updated_at` | `DateTimeField(auto_now=True)` | — | — |

`__str__` returns `"Refound for Order #<order.id>"`. Admin marks `user` read-only.

**Fixture data-integrity observation**: In both `orders_fixtures_en.json` and `orders_fixtures_fa.json`, 19 of the 20 `orders.refoundrequest` records reference a `user` whose PK differs from the `user` PK of the referenced order (only refund PK 10 matches its order owner). The schema allows this, and `get_refund_history(user_id)` filters only by `RefoundRequest.user_id` while selecting `order` fields. This means a fixture customer's refund-history tool result can include refund records tied to orders owned by another fixture user. It is not a database constraint; it is data in the provided fixtures and a limitation of the tool query.

### `TrackingStatusType` and `Tracking`

`TrackingStatusType(models.TextChoices)` defines 16 statuses:

| Value | Label | Value | Label |
|---|---|---|---|
| `"unknown"` | `"Unknown"` | `"at_origin"` | `"At Origin"` |
| `"registered"` | `"Registered"` | `"at_sorting_center"` | `"At Sorting Center"` |
| `"picked_up"` | `"Picked Up"` | `"departed_facility"` | `"Departed Facility"` |
| `"in_transit"` | `"In Transit"` | `"arrived_at_destination"` | `"Arrived At Destination"` |
| `"out_for_delivery"` | `"Out For Delivery"` | `"delivery_attempted"` | `"Delivery Attempted"` |
| `"delayed"` | `"Delayed"` | `"exception"` | `"Exception"` |
| `"available_for_pickup"` | `"Available For Pickup"` | `"delivered"` | `"Delivered"` |
| `"returned"` | `"Returned"` | `"cancelled"` | `"Cancelled"` |

| Field | Django field | Constraints/options | Notes |
|---|---|---|---|
| `id` | auto primary key | — | — |
| `order` | `ForeignKey(Order, on_delete=CASCADE, related_name="trackings")` | required | Multiple tracking rows may exist per order (no unique constraint); tool selects newest by `-created_at`. |
| `status` | `CharField(max_length=25, choices=TrackingStatusType.choices, default=TrackingStatusType.UNKNOWN)` | required, default unknown | Tool returns raw value, not display label. |
| `location` | `TextField(null=True, blank=True)` | nullable/blank | Last known location text. |
| `delay_reason` | `TextField(null=True, blank=True)` | nullable/blank | Delay explanation text. |
| `estimated_delivery` | `DateTimeField(null=True, blank=True)` | nullable/blank | Estimated delivery timestamp. |
| `created_at` | `DateTimeField(auto_now_add=True)` | — | Tool's `last_update` is `"N days ago"` based on this row creation time, not a separate event timestamp column. |
| `updated_at` | `DateTimeField(auto_now=True)` | — | — |

`__str__` returns `f"({self.status}) #{self.order.tracking_number}"`. There is no separate `TrackingEvent` history model; tracking updates would be new `Tracking` rows or edits to existing rows, though the UI/tool only reads data and no tool writes tracking records.

## Support App Models (`support/models.py`)

### `Conversation`

| Field | Django field | Constraints/options | Notes |
|---|---|---|---|
| `id` | auto primary key | — | — |
| `user` | `ForeignKey(User, on_delete=CASCADE, related_name="conversations")` | required | Conversation owner. |
| `order` | `ForeignKey(Order, on_delete=CASCADE, related_name="conversations")` | required | Order the conversation is about. |
| `created_at` | `DateTimeField(auto_now_add=True)` | — | Staff dashboard orders by `-created_at`. |
| `updated_at` | `DateTimeField(auto_now=True)` | — | — |

There is **no unique constraint** on `(user, order)`. The application code assumes at most one conversation per user/order:

- `support.views.chat` uses `Conversation.objects.get_or_create(user=user, order=order)`.
- `orders.views.orders_detail` uses `Conversation.objects.get(user=user, order=order)` and catches only `DoesNotExist`. If duplicate conversations are created (e.g., concurrency, manual admin creation, or data import), `get()` can raise `MultipleObjectsReturned` and the order detail page can error; `get_or_create` can also raise `MultipleObjectsReturned` when duplicates already exist.

Properties (not DB fields):

- `manager_involved`: returns `self.agentlogs.filter(event_type=AgentLogEventType.MANAGER).exists()`.
- `risk_assessed`: returns `self.agentlogs.filter(event_type=AgentLogEventType.RISK).exists()`.

`__str__` returns `f"Conversation #{self.id} - {self.user.username} / Order #{self.order.tracking_number}"`.

### `MessageRoleType` and `Message`

`MessageRoleType(models.TextChoices)`:

| Value | Label |
|---|---|
| `"user"` | `"User"` |
| `"assistant"` | `"Assistant"` |

| Field | Django field | Constraints/options | Notes |
|---|---|---|---|
| `id` | auto primary key | — | — |
| `conversation` | `ForeignKey(Conversation, on_delete=CASCADE, related_name="messages")` | required | Parent conversation. |
| `role` | `CharField(max_length=10, choices=MessageRoleType.choices)` | required | Only `user` and `assistant` are stored. Tool calls/results are not persisted here. |
| `content` | `TextField()` | required | Message text. |
| `created_at` | `DateTimeField(auto_now_add=True)` | — | Ordered ascending when loaded. |
| `updated_at` | `DateTimeField(auto_now=True)` | — | — |

`__str__` returns `f"{self.role}: {self.content[:50]}"`.

### `AgentLogEventType` and `AgentLog`

`AgentLogEventType(models.TextChoices)`:

| Value | Label |
|---|---|
| `"support"` | `"Support Agent"` |
| `"tool_call"` | `"Tool Call"` |
| `"tool_result"` | `"Tool Result"` |
| `"manager"` | `"Manager Agent"` |
| `"risk"` | `"Risk Agent"` |
| `"final"` | `"Final Reply"` |

| Field | Django field | Constraints/options | Notes |
|---|---|---|---|
| `id` | auto primary key | — | — |
| `conversation` | `ForeignKey(Conversation, on_delete=CASCADE, related_name="agentlogs")` | required | Parent conversation. |
| `event_type` | `CharField(max_length=25, choices=AgentLogEventType.choices)` | required | Values above. |
| `message` | `TextField()` | required | Usually JSON text produced by logging helpers, or plain strings; includes full prompts, model responses, tool payloads, and final fallback/reply text. |
| `created_at` | `DateTimeField(auto_now_add=True)` | — | Ordered ascending in staff conversation view. |
| `updated_at` | `DateTimeField(auto_now=True)` | — | — |

`__str__` returns `f"[{self.get_event_type_display()}] Conversation #{self.conversation.id}"`. `AgentLog` is append-only from the application code; `AgentLogAdmin` exposes it read-only to staff (`has_change_permission` returns `is_staff`, `fieldsets` make fields read-only, add permission disabled). Logs may contain personal conversation content; access should be restricted to staff.

## Migrations

| Migration | Generated by | Contents |
|---|---|---|
| `orders/migrations/0001_initial.py` | Django 6.1.3 on 2026-12-06 06:35 | `Product`, `Order`, `RefoundRequest`, `Tracking` with all fields and FK relations; depends on `settings.AUTH_USER_MODEL`. |
| `support/migrations/0001_initial.py` | Django 6.1.3 on 2026-12-06 06:35 | `Conversation`, `AgentLog`, `Message`; depends on `orders.0001_initial` and swappable auth user. |

No later migrations exist in the repository. Applying migrations creates SQLite tables and indexes:

```bash
python manage.py migrate
python manage.py showmigrations
```

In the inspected read-only SQLite database, `django_migrations` contains 20 applied migration rows and all application tables exist. Because `db.sqlite3` is ignored by `.gitignore`, a clean clone will create a new SQLite file when migrations run.

## Fixtures

Both fixtures live in `orders/fixtures/`:

- `orders_fixtures_en.json`
- `orders_fixtures_fa.json`

Verified structure for both files:

| Model label | Count | PK range |
|---|---|---|
| `auth.user` | 10 | 1–10 |
| `orders.product` | 30 | 1–30 |
| `orders.order` | 50 | 1–50 |
| `orders.refoundrequest` | 20 | 1–20 |
| `orders.tracking` | 50 | 1–50 |

All references in the fixtures resolve: every order references a valid user and product (or null product), every refund references an existing order, and every tracking row references an existing order. No duplicate PK pairs exist within either file, and order tracking numbers are distinct within each file. However, 19/20 refunds reference a user different from the order owner, as noted above.

### Loading commands and cautions

```bash
# Choose exactly one
python manage.py loaddata orders_fixtures_en.json
# or
python manage.py loaddata orders_fixtures_fa.json
```

- Both files contain the same primary keys and model labels, so loading both overwrites records rather than adding a second dataset. Do not load both blindly.
- Load fixtures **before** creating your own superuser if you care about preserving user PK 1–10; otherwise the fixture's `auth.user` PK 1 can overwrite your first superuser account (including setting `is_superuser=False`).
- English fixture users share one pre-hashed PBKDF2 password string (all 10 records share the same hash); the plaintext password is not documented anywhere in the repository. Persian fixture users have password value `"!"` (Django unusable password), so they cannot log in until a password is set.
- Use `python manage.py changepassword <username>` or create your own superuser with `python manage.py createsuperuser`.
- Fixture loading is independent of ChromaDB; it only touches SQLite auth/orders tables.

### Differences between English and Persian fixtures

Both fixtures share identical keys, IDs, usernames, emails, dates, amounts/prices, statuses, carriers, tracking numbers, and relational references. They differ in these localized fields:

| Model.field | Differing records | Localization content |
|---|---|---|
| `auth.user.first_name` | 10/10 | English vs Persian first names. |
| `auth.user.last_name` | 10/10 | English vs Persian last names. |
| `auth.user.password` | 10/10 | EN: shared PBKDF2 hash; FA: `"!"` unusable marker. |
| `orders.product.name` | 30/30 | Product names translated. |
| `orders.product.category` | 30/30 | Categories translated. |
| `orders.product.description` | 3/30 | Three differing descriptions (others identical). |
| `orders.order.product_name` | 50/50 | Denormalized product names translated. |
| `orders.refoundrequest.description` | 20/20 | Refund descriptions translated. |
| `orders.tracking.location` | 37/50 | Tracking locations translated. |
| `orders.tracking.delay_reason` | 1/50 | One translated delay reason. |

Note that `orders.order.delivery` is identical between EN and FA fixtures in the inspected files, as are `orders.order.carrier`, `orders.order.status`, `orders.order.amount`, and all product/order/refund/tracking timestamps and foreign keys.

## Relational DB vs. Vector DB

| Aspect | SQLite relational database | ChromaDB vector store |
|---|---|---|
| Location | `db.sqlite3` at project root (`BASE_DIR`) | `./chromadb/` relative to working directory |
| Managed by | Django ORM/migrations | `chromadb.PersistentClient` in `support/rag.py` at module import |
| Data | Users, products, orders, refunds, trackings, conversations, messages, agent logs, Django auth/admin/session tables | Knowledge-base chunks and embeddings in collection `shadrag` |
| Query style | Structured ORM filters, foreign keys, ordered reads | Vector similarity query `collection.query(query_texts=[query], n_results=3)` |
| Source of truth | Application state and conversation/log records | Generated from `docs/policy/*.pdf` via manual `load_documents()` |
| Write behavior | Migrations, fixture loading, web views, agent log writes, admin edits | Only `load_documents()` via `collection.add` (no automatic writes during chat) |
| Inspected workspace state | Standard Django tables + 50 orders, 30 products, 20 refunds, 50 trackings, 10-fixture users plus additional runtime user, conversations/messages/logs | Collection `shadrag`, dimension 384, 12 vector records (`*_pdf_0` through `*_pdf_3`) |
| Privacy consideration | Contains user/auth and conversation data; admin/staff only for logs and profiles | Contains policy document text only (fictional company policy PDFs), not customer records |

## Database-Related Operational Notes

- `db.sqlite3` is ignored by `.gitignore` (`*.sqlite3`), so do not rely on a committed database for setup; run migrations and load a fixture.
- Do not edit SQLite or ChromaDB files manually for documentation or normal operation. Use Django ORM/admin and the documented RAG function.
- There is no database backup/rotation code in the project, and no cleanup job for accumulated `AgentLog` payloads (which store full prompts/histories).
- The `MAILERS` dictionary in `core/settings.py` is not a standard Django email setting and does not interact with the database or any implemented email feature.
