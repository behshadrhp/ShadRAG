# Configuration

This document lists all configuration actually present in ShadRAG and identifies values hardcoded in Python modules. ShadRAG does **not** implement `.env` loading or read application settings from environment variables (the only `os.environ` usage is `DJANGO_SETTINGS_MODULE` default assignment in `manage.py`, `core/asgi.py`, and `core/wsgi.py`). Therefore, no `.env.example` is provided; such a file would not be read by the code.

## Django Settings (`core/settings.py`)

| Setting | Actual value in source | Notes |
|---|---|---|
| `BASE_DIR` | `Path(__file__).resolve().parent.parent` | Project root path. |
| `SECRET_KEY` | Hardcoded Django-generated string (`'django-insecure-...'`) committed in `core/settings.py` | Development default. Should be replaced with a secret in any real/production deployment; not environment-configurable in current code. |
| `DEBUG` | `True` | Development mode; exposes verbose errors. |
| `ALLOWED_HOSTS` | `[]` | Empty list; local development hosts work under Django's DEBUG behavior; external deployments need configuration. |
| `INSTALLED_APPS` | Django contrib: `admin`, `auth`, `contenttypes`, `sessions`, `messages`, `staticfiles`; local apps: `orders`, `support` | No DRF, no third-party Django apps. |
| `MIDDLEWARE` | `SecurityMiddleware`, `SessionMiddleware`, `CommonMiddleware`, `CsrfViewMiddleware`, `AuthenticationMiddleware`, `MessageMiddleware`, `XFrameOptionsMiddleware` | Standard Django stack; CSRF protection active. |
| `ROOT_URLCONF` | `'core.urls'` | Root routing in `core/urls.py`. |
| `TEMPLATES` | `DjangoTemplates`, `DIRS: ['templates']`, `APP_DIRS: True`, context processors `request`, `auth`, `messages` | `DIRS` uses a relative path, so it resolves relative to the process working directory. E.g., run from repository root. |
| `WSGI_APPLICATION` | `'core.wsgi.application'` | Standard WSGI config. |
| `DATABASES['default']` | `ENGINE: 'django.db.backends.sqlite3'`, `NAME: BASE_DIR / 'db.sqlite3'` | SQLite file database. |
| `AUTH_PASSWORD_VALIDATORS` | Django defaults: `UserAttributeSimilarityValidator`, `MinimumLengthValidator`, `CommonPasswordValidator`, `NumericPasswordValidator` | Standard validation for password-setting flows (createsuperuser/changepassword/admin); login just authenticates. |
| `LANGUAGE_CODE` | `'en-us'` | Templates are English HTML; Persian fixture data is stored as text, no UI localization/i18n translation files exist. |
| `TIME_ZONE` | `'UTC'` | `USE_TZ = True`; tools use `timezone.now()`/`timezone.localtime()` for some outputs. |
| `USE_I18N` | `True` | Django default. |
| `USE_TZ` | `True` | Timezone-aware datetimes. |
| `STATIC_URL` | `'static/'` | No `STATICFILES_DIRS`, no `STATIC_ROOT`, no static directory; templates use inline CSS/JS and CDN fonts/icons. |
| `MAILERS` | `{'default': {'BACKEND': 'django.core.mail.backends.console.EmailBackend'}}` | **Non-standard key**: Django's built-in email setting is `EMAIL_BACKEND`; `MAILERS` is not a recognized Django 6 settings key and no source code reads it or sends email. Treat as unused/possibly intended placeholder; do not rely on it for email functionality. |
| `LOGIN_REDIRECT_URL` | `'/orders/'` | Used after successful `LoginView` POST when no `next`. |
| `LOGOUT_REDIRECT_URL` | `'/login/'` | Used after `LogoutView` POST. |
| `LOGIN_URL` | `'/login/'` | Used by `@login_required` and `@staff_member_required` redirects. |

Settings not present (and therefore using Django defaults or no implementation):

- No `MEDIA_URL`/`MEDIA_ROOT`, no file upload handling.
- No `DEFAULT_AUTO_FIELD` explicitly set in `settings.py` (models' migrations generated `BigAutoField` primary keys).
- No custom `AUTH_USER_MODEL` (uses Django's default `auth.User`).
- No `EMAIL_BACKEND`, `EMAIL_HOST`, etc. (aside from the non-standard `MAILERS` above).
- No CORS package/headers, no REST framework settings, no Celery/Redis/cache configuration.
- No logging configuration dictionary; code uses module loggers (`logging.getLogger(__name__)`) with Django defaults.
- No database connection pooling/extra DB config; SQLite options are Django defaults.
- No environment variable parsing for Django settings.

## Authentication and URL Configuration

Root URL patterns (`core/urls.py`):

```python
urlpatterns = [
    path("admin/", admin.site.urls),

    # INDEX PAGE
    path("", TemplateView.as_view(template_name="home/index.html"), name="index"),

    # AUTHENTICATION
    path("login/", auth_views.LoginView.as_view(template_name="accounts/login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),

    # INTERNAL APP
    path("orders/", include("orders.urls")),
    path("support/", include("support.urls")),
]
```

No custom registration/password-reset URLs exist. User creation and password management are available through Django admin (`/admin/`) and management commands (`createsuperuser`, `changepassword`, `shell`).

## Hardcoded AI/Agent Configuration (`support/agents.py`)

| Constant/value | Location | Value | Notes |
|---|---|---|---|
| `MODEL_NAME` | `support/agents.py` | `"gemma4:e2b"` | Used for all `ollama.chat(...)` calls (Mira, Manager, Risk). No environment override. |
| `MAX_SUPPORT_TOOL_ROUNDS` | `support/agents.py` | `8` | Maximum Ollama tool loop rounds for Mira. |
| `MAX_RISK_TOOL_ROUNDS` | `support/agents.py` | `4` | Maximum tool loop rounds for risk agent. |
| `SUPPORT_SYSTEM_PROMPT` | `support/agents.py` | Multi-line string | Mira's static system prompt. Edit the constant to customize behavior; watch for prompt/identity inconsistencies (e.g., "CoolBreeze AC" reference). |
| `MANAGER_SYSTEM_PROMPT` | `support/agents.py` | Multi-line string | Manager agent prompt; contains "CASE SUMMARY PROVIDED BY MAYA" label. |
| `RISK_SYSTEM_PROMPT` | `support/agents.py` | Multi-line string | Fraud risk analyst prompt. |
| `SUPPORT_TOOLS` | `support/agents.py` | List of 5 tool schemas | Order, refund, delivery, escalation, knowledge-base tools. |
| `RISK_TOOLS` | `support/agents.py` | List of 1 tool schema | `get_customer_risk_profile`. |
| `allowed_tools` (support) | inside `run_support_agent` | Set of 5 names | Gates LLM tool calls. |
| `allowed_tools` (risk) | inside `run_risk_agent` | `{"get_customer_risk_profile"}` | Gates LLM tool calls for risk. |
| Escalation validation patterns | `is_explicit_manager_request` | Hardcoded regex/substring lists | English and Persian manager/human request patterns; edit function to extend. |
| Refund reason validation | `has_customer_provided_refund_reason` | Hardcoded generic phrase list, min length 5 | Substring checks against normalized user messages. |
| Fallback messages | in agent functions | Hardcoded strings | Fixed English fallback text for model error/no content/max rounds/blocked escalation. |
| Tool description strings and schemas | `SUPPORT_TOOLS`, `RISK_TOOLS` | JSON dictionaries | Must match names implemented in `execute_tool`/`support/tools.py`; no automatic schema validation. |

### Ollama host/model configuration

- The application calls `ollama.chat` imported via `from ollama import chat`; it does **not** pass a `host`, `client`, or timeout parameter.
- ShadRAG does not define an `OLLAMA_HOST` setting or read environment variables for Ollama. It relies on the installed `ollama` Python package's default client endpoint/behavior to reach the local Ollama service.
- If you need to change the model, edit `MODEL_NAME` in `support/agents.py` and ensure `ollama pull <model>` for the new model (and tool-calling compatibility) or install/customize a wrapper. There is no UI or settings switch for model selection.
- No system/tool options (temperature, top_p, context window, seed, streaming) are configured.

## Hardcoded RAG/ChromaDB Configuration (`support/rag.py`)

| Constant/value | Location | Actual value | Notes |
|---|---|---|---|
| ChromaDB client | `support/rag.py` module level | `chromadb.PersistentClient(path="./chromadb")` | Relative path to process CWD; opened at import time. Not `BASE_DIR`-based. |
| Embedding function | `support/rag.py` | `DefaultEmbeddingFunction()` from `chromadb.utils.embedding_functions` | ChromaDB built-in default; no model name configured in ShadRAG. Observed persisted vector dimension: 384. |
| Collection name | `support/rag.py` | `"shadrag"` | Created/opened with `get_or_create_collection(name="shadrag", embedding_function=embedding_fn)`. |
| Ingestion folder | `load_documents()` | `"docs/policy/"` | Relative path; scans `.pdf` files via `os.listdir` (unsorted). |
| Chunk size | `chunk_text(text, size=1000)` | default `1000` | Called from `load_documents()` as `chunk_text(raw_text, size=1000)`; approximate word-length character counter; no overlap. |
| Chunk IDs | `load_documents()` | `f"{filename}_{i}"` | Deterministic IDs; no custom metadata passed to `collection.add`. |
| Retrieval count | `search_knowledge_base()` | `n_results=3` | Fixed top-3 ChromaDB query, no score threshold/metadata filter. |
| Empty retrieval message | `search_knowledge_base()` | `"No relevant information found in company documents."` | Fixed string returned when `results["documents"][0]` is empty. |
| Distance/metric/index settings | Not set in ShadRAG code | Persisted collection schema shows Chroma default/recorded config: HNSW `space: l2`, `ef_construction: 100`, `max_neighbors: 16`, `ef_search: 100`, `batch_size: 100` | Derived from read-only Chroma metadata; changing requires code/config changes, not available in Django settings. |

See [RAG](rag.md) for the full ingestion/retrieval contract and limitations (manual ingestion, no reset/upsert, warranty PDF mismatch).

## Dependency and Python Configuration

### `requirements.txt`

```text
django
ollama
chromadb
pypdf
```

- Four unpinned dependencies. `pip install -r requirements.txt` installs latest compatible releases at the time of installation. `pypdf` is used in `support/rag.py`; `chromadb` in `support/rag.py`; `ollama` in `support/agents.py` and `test_ai.py`; `django` throughout.
- No version pins/constraints or hashes; no `requirements-dev.txt`, `pyproject.toml`, `setup.py`, `poetry.lock`, or `Pipfile.lock`.

### `Pipfile`

```toml
[[source]]
url = "https://pypi.org/simple"
verify_ssl = true
name = "pypi"

[packages]

[dev-packages]

[requires]
python_version = "3.13"
```

- **Inconsistency**: `[packages]` and `[dev-packages]` are empty even though `requirements.txt` lists the four runtime dependencies. `Pipfile` only specifies PyPI source, SSL verification, and Python 3.13.
- No `Pipfile.lock` exists.
- `.vscode/settings.json` sets `"python-envs.defaultEnvManager": "ms-python.python:pipenv"`, indicating an editor preference for Pipenv, but the application cannot be installed via the current empty Pipfile without adding dependencies or using `requirements.txt` with pip. Documentation recommends pip + `requirements.txt` for reproducible setup.
- `.gitignore` ignores `*Pipfile` and `*Pipfile.lock` patterns; `Pipfile` is nevertheless tracked in the repository.

### Python version and Django version

- `Pipfile` declares Python 3.13; the committed `__pycache__` files are `cpython-313`, and the inspection environment Python was 3.13.5.
- Migrations and settings docstrings reference **Django 6.1.3** (`orders/migrations/0001_initial.py`, `support/migrations/0001_initial.py`, `core/settings.py` comments). `requirements.txt` leaves Django unpinned; installing a Django release incompatible with the committed migrations/behavior is a reproducibility risk. Use Python 3.13 and a Django release consistent with 6.1.3 for matching behavior.

### Other config files

- `manage.py`, `core/asgi.py`, `core/wsgi.py` set `DJANGO_SETTINGS_MODULE` via `os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')`. This is the only environment-variable interaction in the project.
- `utils/identifiers/random.py` uses `django.utils.timezone` and `secrets.randbelow(1_000_000)`; no configurable prefix/format beyond code edits.
- `.gitignore` ignores `*.sqlite3`, `__pycache__/`, `*.pyc`, media/static outputs, logs, IDE files, and `*Pipfile`/`*Pipfile.lock`.
- No `.env`, `.env.example`, Dockerfile, docker-compose, CI workflow, nginx/gunicorn config, or database URL config is present.

## Configuration Security and Deployment Notes (Current State)

These are properties of the current configuration, not implemented hardening features:

- `DEBUG = True` and a hardcoded `SECRET_KEY` in committed source are development defaults; not suitable for production.
- `ALLOWED_HOSTS = []` works for local development addresses; external deployments require configuration (currently would require editing settings, since no env support exists).
- No HTTPS/security settings (e.g., secure cookies/HSTS) are configured beyond Django defaults.
- `support.views.chat` lacks `@login_required`/`@require_POST` and parses JSON without exception handling; `orders.views.orders_detail` does not scope orders to `request.user`; `support/urls.py` has no SSE endpoint referenced by the staff template; `orders/admin.py` contains invalid `TrackingAdmin.search_fields` lookup `order__trucking_number`. These are source-code behaviors to consider before deployment or extension.
- There is no `.env.example` by design because environment-based configuration is not implemented.

## Related Documents

- [Installation](installation.md) — commands based on this configuration.
- [Architecture](architecture.md) — how these settings shape request flow.
- [RAG](rag.md) — ChromaDB path/collection/ingestion details.
- [AI Agent](ai-agent.md) — model/prompt/tool constants.
- [Troubleshooting](troubleshooting.md) — fixing configuration-runtime failures.
