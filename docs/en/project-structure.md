# Project Structure

This document maps the repository files and explains what each one actually does based on source inspection. Files under `docs/en/` and `docs/fa/` are this bilingual documentation set; `docs/policy/` contains the original RAG knowledge-base PDFs and must be preserved.

## Directory Tree

```text
ShadRAG/
├── manage.py
├── requirements.txt
├── Pipfile
├── LICENSE
├── README.md
├── test_ai.py
├── .gitignore
├── .vscode/
│   └── settings.json
├── core/
│   ├── __init__.py
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
├── orders/
│   ├── __init__.py
│   ├── apps.py
│   ├── models.py
│   ├── views.py
│   ├── urls.py
│   ├── admin.py
│   ├── tests.py
│   ├── fixtures/
│   │   ├── orders_fixtures_en.json
│   │   └── orders_fixtures_fa.json
│   └── migrations/
│       ├── __init__.py
│       └── 0001_initial.py
├── support/
│   ├── __init__.py
│   ├── apps.py
│   ├── models.py
│   ├── agents.py
│   ├── tools.py
│   ├── rag.py
│   ├── views.py
│   ├── urls.py
│   ├── admin.py
│   ├── tests.py
│   └── migrations/
│       ├── __init__.py
│       └── 0001_initial.py
├── templates/
│   ├── accounts/
│   │   └── login.html
│   ├── home/
│   │   └── index.html
│   ├── orders/
│   │   ├── order_list.html
│   │   └── order_detail.html
│   └── support/
│       ├── dashboard_base.html
│       ├── dashboard.html
│       └── conversation_detail.html
├── utils/
│   └── identifiers/
│       └── random.py
├── docs/
│   ├── en/          # this documentation set
│   ├── fa/          # Persian documentation set
│   └── policy/
│       ├── product_faq.pdf
│       ├── refund_policy.pdf
│       └── warranty_policy.pdf
├── chromadb/        # persisted ChromaDB files (runtime/vector store)
└── db.sqlite3       # local SQLite database (runtime; gitignored)
```

`__pycache__/` directories are generated Python bytecode and are not source files. They are omitted above.

## Root Files

| Path | Purpose | Verified details |
|---|---|---|
| `manage.py` | Django CLI entry point | Sets `DJANGO_SETTINGS_MODULE=core.settings`; calls `execute_from_command_line`. |
| `requirements.txt` | Python dependencies | Four unpinned entries: `django`, `ollama`, `chromadb`, `pypdf`. |
| `Pipfile` | Pipenv metadata | Declares `python_version = "3.13"` and PyPI source; `[packages]` and `[dev-packages]` are empty. No `Pipfile.lock` exists. |
| `LICENSE` | License | MIT License, Copyright (c) 2026 Behshad RahmanPour. |
| `README.md` | Project landing page | English overview, demo video placeholder, quick start, documentation links. |
| `test_ai.py` | Standalone scratch script | Imports `chat`, `generate`, `ChatResponse` from `ollama`; calls `generate(model="gemma3-4b:latest", prompt="say hello")` and prints elapsed time. Not imported by Django. It is untracked in Git in the inspected workspace. |
| `.gitignore` | Ignore rules | Ignores `*.sqlite3`, `__pycache__`, `*.pyc`, media/static output, and also `*Pipfile` / `*Pipfile.lock` (even though `Pipfile` is tracked). |
| `.vscode/settings.json` | Editor setting | Sets `"python-envs.defaultEnvManager": "ms-python.python:pipenv"`. Does not configure project behavior. |

## `core/` — Django Project Configuration

| File | Responsibility |
|---|---|
| `core/settings.py` | Django settings: hardcoded `SECRET_KEY`, `DEBUG=True`, `ALLOWED_HOSTS=[]`, `INSTALLED_APPS` (Django contrib apps plus `orders`, `support`), standard middleware, `TEMPLATES` with `DIRS=['templates']`, SQLite database, password validators, `LANGUAGE_CODE='en-us'`, `TIME_ZONE='UTC'`, `STATIC_URL='static/'`, non-standard `MAILERS` dict, auth redirect URLs. No environment variable loading. |
| `core/urls.py` | Root URL patterns: `/admin/`, `/` (`home/index.html`), `/login/`, `/logout/`, `/orders/` include, `/support/` include. |
| `core/asgi.py` | ASGI application via `get_asgi_application()`, setting `core.settings`. |
| `core/wsgi.py` | WSGI application via `get_wsgi_application()`, setting `core.settings`. |
| `core/__init__.py` | Empty package marker. |

## `orders/` — Order Management App

| File | Responsibility |
|---|---|
| `orders/apps.py` | `OrdersConfig` with `name = 'orders'`. |
| `orders/models.py` | `Product`, `OrderStatusType`, `Order`, `RefoundRequestStatusType`, `RefoundRequest`, `TrackingStatusType`, `Tracking`; imports `unique_truck_number_string` from `utils.identifiers.random` as the default for `Order.tracking_number`. |
| `orders/views.py` | `orders_list` and `orders_detail` function views decorated with `@login_required`. |
| `orders/urls.py` | Routes `""` → `orders_list` (`name="orders_list"`) and `"<int:order_id>/"` → `orders_detail` (`name="order_detail"`). |
| `orders/admin.py` | Django admin registrations for `Product`, `Order`, `RefoundRequest`, `Tracking` with badges, filters, search, fieldsets, autocomplete fields, and superuser-only add/change/delete checks. Contains invalid search lookup `order__trucking_number` in `TrackingAdmin.search_fields`. |
| `orders/tests.py` | Contains only the default `TestCase` import and comment; no tests are implemented. |
| `orders/migrations/0001_initial.py` | Initial schema migration generated by Django 6.1.3 on 2026-12-06; depends on swappable auth user. |
| `orders/fixtures/orders_fixtures_en.json` | 160 English sample objects across five models (see [Orders](orders.md)). |
| `orders/fixtures/orders_fixtures_fa.json` | 160 Persian sample objects with the same primary keys and structure, localized text fields, and unusable user passwords (`!`). |

## `support/` — Conversations, AI Agents, Tools, RAG, Staff Views

| File | Responsibility |
|---|---|
| `support/apps.py` | `SupportConfig` with `name = 'support'`. |
| `support/models.py` | `Conversation` (with `manager_involved` and `risk_assessed` properties), `MessageRoleType`, `Message`, `AgentLogEventType`, `AgentLog`. |
| `support/agents.py` | LLM orchestration and prompts: constants `MODEL_NAME = "gemma4:e2b"`, `MAX_SUPPORT_TOOL_ROUNDS = 8`, `MAX_RISK_TOOL_ROUNDS = 4`; helper validation/serialization/logging functions; `SUPPORT_TOOLS` and `RISK_TOOLS` JSON schemas; `execute_tool`; `run_support_agent`; `run_manager_agent`; `run_risk_agent`; three system prompt constants. |
| `support/tools.py` | Python tool implementations: `get_order_details`, `get_refund_history`, `check_delivery_status`, `get_customer_risk_profile`, `rag_knowledge`; imports `search_knowledge_base` from `support.rag`. Also imports `RefoundRequestStatusType` (used to build the risk status counts). |
| `support/rag.py` | Module-level ChromaDB `PersistentClient(path="./chromadb")`, `DefaultEmbeddingFunction()`, `get_or_create_collection(name="shadrag", ...)`; functions `chunk_text(text, size=1000)`, `load_documents()`, `search_knowledge_base(query)`. |
| `support/views.py` | `chat` JSON endpoint (no login/POST decorators), `dashboard` and `conversation_detail` staff-only views. |
| `support/urls.py` | Routes for `chat/<int:order_id>/` (unnamed), `dashboard/`, and `dashboard/<int:conversation_id>/`. No SSE stream route. |
| `support/admin.py` | Custom admin registrations for `Conversation`, `Message`, `AgentLog` with inline read-only logs/messages, badges, JSON formatting, progress/property annotations, and permission hooks. |
| `support/tests.py` | Default placeholder only; no tests. |
| `support/migrations/0001_initial.py` | Initial schema migration generated by Django 6.1.3 on 2026-12-06; depends on `orders.0001_initial` and swappable auth user. |

## `templates/` — Server-Rendered Frontend

All templates live at the top-level `templates/` directory configured via `TEMPLATES[0]["DIRS"]`. They use inline CSS and JavaScript, with external Google Fonts and Material Symbols links.

| Template | Role |
|---|---|
| `templates/accounts/login.html` | Standalone login page for Django `LoginView`; username/password form, CSRF token, hidden `next`, error display, password visibility toggle. |
| `templates/home/index.html` | Public landing page; links to login, orders list, staff dashboard; theme button toggles a class with no dark-mode CSS; displays current year via JavaScript. |
| `templates/orders/order_list.html` | Authenticated customer order cards with status badges, amount display using the `₹` symbol, link to order detail, and logout form. |
| `templates/orders/order_detail.html` | Order details, refund list, previous chat messages, hidden chat panel toggled by `showChat()`/`hideChat()`, and `fetch()` JavaScript posting JSON to `/support/chat/{{ order.id }}/` with `X-CSRFToken`. |
| `templates/support/dashboard_base.html` | Base layout for staff support pages (`block title`, `page_title`, `extra_css`, `content`, `extra_js`); sidebar, topbar, logout form. |
| `templates/support/dashboard.html` | Conversation list table showing customer, order, product, `manager_involved`, `risk_assessed`, order status, date, and detail link. |
| `templates/support/conversation_detail.html` | Staff conversation transcript and agent-activity log viewer with JSON tree rendering; JavaScript attempts `EventSource('/support/dashboard/stream/<id>/')` against a route that is not implemented. |

## `utils/`

- `utils/identifiers/random.py` defines `unique_truck_number_string()` using `timezone.now()` and `secrets.randbelow(1_000_000)`, returning `TRK<YY><MM><6 digits>`. Despite the name, it does not check or guarantee uniqueness; `Order.tracking_number` has no unique constraint.
- There is no `__init__.py` under `utils/` or `utils/identifiers/`; Python resolves them as namespace packages from the project root on `sys.path`.

## `docs/`

- `docs/policy/product_faq.pdf` (4 pages), `docs/policy/refund_policy.pdf` (4 pages), `docs/policy/warranty_policy.pdf` (5 pages): knowledge-base PDFs read by `support/rag.py:load_documents()`. Extracted contents and the warranty/refund file anomaly are documented in [RAG](rag.md). These files were not modified.
- `docs/en/`: English documentation (13 Markdown files including its `README.md`).
- `docs/fa/`: Persian documentation (13 Markdown files including its `README.md`).

## Runtime / Generated Directories

| Path | Nature |
|---|---|
| `chromadb/` | Persisted vector store used by `chromadb.PersistentClient(path="./chromadb")`. In the inspected workspace it contains `chroma.sqlite3` and a segment directory with binary index files; the Chroma database has one collection `shadrag` with 12 embeddings. It is opened at `support.rag` import time and can be created/updated by `load_documents()`. Do not edit it manually. |
| `db.sqlite3` | SQLite database at `BASE_DIR / "db.sqlite3"` created/applied by migrations. Ignored by `.gitignore` (`*.sqlite3`). Contains Django auth/admin/session tables plus application tables; in the inspected workspace it includes sample data and conversations/logs. |
| `__pycache__/` | Python bytecode generated by running/compiling code; ignored by `.gitignore`. |

## Missing or Unimplemented Areas Visible in the Tree

- No `orders/management/` or `support/management/` commands exist; there is no command for RAG ingestion/reset.
- No static asset directory or CSS/JS pipeline is configured; all page styling is inline.
- No registration, password-reset, or profile templates/routes exist; only login/logout and admin user management.
- No test implementation exists in `orders/tests.py` or `support/tests.py`.
- No streaming endpoint exists for the conversation detail SSE client.
- No `.env` loader or environment variable configuration module exists.
- No Docker/Redis/PostgreSQL configuration is present or required by source code.
