# Installation

This guide describes how to run ShadRAG locally on Linux, macOS, or Windows. The application is designed to run with Python, Django, SQLite3, ChromaDB, and a local Ollama installation. No Docker, Redis, PostgreSQL, or cloud AI API is required.

> **Startup path note:** Loading the root URL configuration imports `support.urls` → `support.views` → `support.agents` → `support.tools` → `support.rag`, which opens ChromaDB at `./chromadb` relative to the current working directory. Run Django management commands from the repository root so `./chromadb` and `docs/policy/` resolve correctly.

## Prerequisites

- **Python 3.13**: `Pipfile` declares `python_version = "3.13"`; the committed bytecode and migrations were produced with Python 3.13 (`cpython-313`) and Django 6.1.3. Other Python versions are not verified by the repository.
- **pip** (usually bundled with Python) to install `requirements.txt`.
- **Ollama**: install from [https://ollama.com/](https://ollama.com/). The Ollama Python client (`ollama` package) is listed in `requirements.txt`; it still needs a running Ollama service to answer chat requests.
- **Dependencies from `requirements.txt`**: `django`, `ollama`, `chromadb`, `pypdf` (all unpinned).
- **Disk and RAM**: sufficient space for the Ollama model `gemma4:e2b` and its runtime memory, plus Python packages, ChromaDB files, and SQLite. The repository does not state exact minimum hardware or model-size values. The inspected ChromaDB collection contains 12 small chunks and SQLite sample data is small; the local LLM is the primary resource consumer.
- **A shell** at the repository root for the relative paths used by `support/rag.py` (`./chromadb` and `docs/policy/`).

## Step 1 — Clone the Repository

```bash
git clone <repository-url>
cd ShadRAG
```

Replace `<repository-url>` with the actual Git remote URL. Confirm you are at the repository root; it should contain `manage.py`, `requirements.txt`, `core/`, `orders/`, `support/`, `templates/`, and `docs/policy/`.

## Step 2 — Create a Virtual Environment

Using the standard library `venv` is enough because `requirements.txt` is the usable dependency file (`Pipfile` currently lists no packages).

**Linux / macOS:**

```bash
python3.13 -m venv .venv
source .venv/bin/activate
```

**Windows (PowerShell):**

```powershell
py -3.13 -m venv .venv
.venv\Scripts\Activate.ps1
```

Verify the interpreter:

```bash
python --version
# Expected: Python 3.13.x
```

`Pipfile` and `.vscode/settings.json` reference Pipenv, but Pipenv is not needed to run the application and no `Pipfile.lock` is present. If you prefer Pipenv, you would have to add the four packages to the Pipfile first; this repository does not configure them there.

## Step 3 — Install Dependencies

Install from the actual requirements file:

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

`requirements.txt` contains:

```text
django
ollama
chromadb
pypdf
```

Because versions are not pinned, installation resolves the newest compatible releases at install time. For reproducibility with the committed migrations, use a Django release compatible with Django 6.1.3-generated migrations.

## Step 4 — Install Ollama

Install Ollama from the official website: [https://ollama.com/](https://ollama.com/). Typical platform options:

- **macOS**: download the Ollama app from the official website, install it, and launch it.
- **Windows**: download and run the Windows installer from the official website; Ollama runs a local background service.
- **Linux**: follow the official Linux instructions from the website. The commonly documented convenience command is:

  ```bash
  curl -fsSL https://ollama.com/install.sh | sh
  ```

After installation, verify the Ollama CLI is available:

```bash
ollama --version
```

ShadRAG's code calls `ollama.chat(...)` without configuring a host or port, so it relies on the `ollama` Python client's default local connection behavior to the local Ollama service. No `OLLAMA_HOST` setting is read by ShadRAG's own code.

## Step 5 — Download the Required Model

Pull the exact model used by `support/agents.py` (`MODEL_NAME = "gemma4:e2b"`):

```bash
ollama pull gemma4:e2b
```

Verify it is present:

```bash
ollama list
```

The list should include `gemma4:e2b`. If the model name is missing or tagged differently, the agent's chat requests will fail; see [Troubleshooting](troubleshooting.md).

> Note: `test_ai.py` is an unrelated standalone scratch script that references `gemma3-4b:latest`. The Django application itself uses `gemma4:e2b`.

## Step 6 — Run Database Migrations

The project uses SQLite at `BASE_DIR / "db.sqlite3"`. From the repository root, apply migrations:

```bash
python manage.py migrate
```

This applies Django's built-in migrations and the two app migrations:

- `orders/migrations/0001_initial.py`: creates `Product`, `Order`, `RefoundRequest`, and `Tracking`.
- `support/migrations/0001_initial.py`: creates `Conversation`, `AgentLog`, and `Message`; it depends on `orders.0001_initial` and the swappable user model.

You can inspect migration status with:

```bash
python manage.py showmigrations
```

Migrations are independent of ChromaDB and Ollama; they only need the Python dependencies to be installed.

## Step 7 — Load Sample Fixtures

Two fixture files are provided:

- `orders/fixtures/orders_fixtures_en.json` — English sample data.
- `orders/fixtures/orders_fixtures_fa.json` — Persian sample data.

Verified model labels inside both files:

- `auth.user` (10 records)
- `orders.product` (30 records)
- `orders.order` (50 records)
- `orders.refoundrequest` (20 records)
- `orders.tracking` (50 records)

Load **only one** fixture into a fresh database:

```bash
# English data
python manage.py loaddata orders_fixtures_en.json
```

or:

```bash
# Persian data
python manage.py loaddata orders_fixtures_fa.json
```

Why only one:

- Both files contain 160 objects with the **same primary keys** (users 1–10, products 1–30, orders 1–50, refund requests 1–20, tracking records 1–50). Loading both overwrites records by primary key and replaces Persian/English data with the second file.
- Load fixtures **before** creating your superuser if you rely on fixture user IDs 1–10; otherwise fixture user PK 1 can overwrite the superuser record you created first.
- The fixtures do not provide a plaintext superuser account or documented plaintext password:
  - English fixture users share one precomputed PBKDF2 password hash; the plaintext is not documented in the repository.
  - Persian fixture users have the unusable password marker `!` and cannot log in until a password is set.
- Both fixtures have a data-integrity quirk: 19 of 20 refund requests reference a `user` different from the referenced order's owner. This is documented in [Orders](orders.md) and [Database](database.md); it is not caused by the load command.

## Step 8 — Run the Application

Start Django's development server from the repository root:

```bash
python manage.py runserver
```

Expected default address: `http://127.0.0.1:8000/`. Keep the terminal running while you use the application. Importing `support.urls` also imports `support.views` → `support.agents` → `support.tools` → `support.rag`, which opens the ChromaDB `PersistentClient` at `./chromadb` relative to the current working directory. Run commands from the repository root so relative paths for `./chromadb` and `docs/policy/` resolve correctly.

## Step 9 — Access the Application

Open:

- Home page: [http://127.0.0.1:8000/](http://127.0.0.1:8000/) — public landing page with links to login, orders (redirects to login when anonymous), and the staff dashboard.
- Login page: `http://127.0.0.1:8000/login/` — Django `LoginView` using `templates/accounts/login.html`.
- Logout endpoint: `/logout/` — POST only via Django `LogoutView` (the templates include POST forms with CSRF tokens).
- Orders page (login required): `http://127.0.0.1:8000/orders/`.
- Staff support dashboard (staff required): `http://127.0.0.1:8000/support/dashboard/`.
- Django admin: `http://127.0.0.1:8000/admin/`.

On successful login, Django redirects to `LOGIN_REDIRECT_URL = "/orders/"`. Non-staff users who click the "Support Dashboard" link are redirected by `@staff_member_required`.

## Step 10 — Login and Test

No demo login credentials are documented in the source code or fixtures. Create your own account:

```bash
python manage.py createsuperuser
```

Then sign in at `http://127.0.0.1:8000/login/` with that username/password. A superuser has `is_superuser=True` and `is_staff=True`, so it can access `/orders/`, `/support/dashboard/`, and `/admin/`.

To test as a regular customer account:

- Either create a normal user via Django admin (`/admin/` → Users → Add user) or Django shell, then assign one or more fixture orders to that user in admin if desired; or
- Set a password for an existing fixture user (for example, a user that owns orders) with:

  ```bash
  python manage.py changepassword <username>
  ```

Listing username values is possible in `/admin/` or via `python manage.py shell`; do not expect the fixture's existing password values to be usable.

Recommended smoke test:

1. Sign in and confirm redirect to `/orders/` showing the user's orders (superusers only see their own orders on this page because `orders_list` filters `Order.objects.filter(user=request.user)`).
2. Open an order detail page `/orders/<order_id>/` to confirm order details, refunds (if any), and chat UI.
3. Ensure Ollama is running and `gemma4:e2b` is listed in `ollama list`, then send a chat message such as an order question or a policy question.
4. Verify the reply appears in the chat panel and that `Message` and `AgentLog` records exist for the conversation in `/admin/` or `/support/dashboard/` (as staff).

### Optional: Populate or Rebuild the RAG Knowledge Base

The inspected workspace already has `chromadb/` persisted with 12 chunks (4 each from `product_faq.pdf`, `refund_policy.pdf`, and `warranty_policy.pdf`). `load_documents()` is manual and not called by the web app. On a fresh checkout without persisted vectors, or after deleting `./chromadb` to rebuild, run from the repository root:

```bash
python manage.py shell -c "from support.rag import load_documents; load_documents()"
```

Important:

- It reads every `.pdf` in `docs/policy/` and uses deterministic IDs `filename_<chunk_index>`.
- There is no built-in reset/upsert; running `collection.add` against an existing collection with the same IDs can fail with a duplicate-ID error. See [RAG](rag.md) for limitations and safe rebuild considerations.
- `docs/policy/warranty_policy.pdf` currently contains refund-policy text rather than warranty coverage rules; see [RAG](rag.md).
