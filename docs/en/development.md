# Development Guide

This guide explains how to work on ShadRAG as it exists today, what conventions the codebase follows, and which extension steps are directly supported versus require new implementation. It is based on source inspection; no source code, migrations, fixtures, databases, or ChromaDB data were modified while writing this documentation.

## Development Workflow

1. Follow [Installation](installation.md) to set up Python 3.13, a virtual environment, `pip install -r requirements.txt`, Ollama with `gemma4:e2b`, migrations, one fixture, and a superuser.
2. Ensure Ollama is running (`ollama list` shows `gemma4:e2b`).
3. Start the development server from the repository root:
   ```bash
   python manage.py runserver
   ```
4. Make changes in small increments; use Django admin (`/admin/`), staff dashboard (`/support/dashboard/`), and browser DevTools/terminal logs for debugging.
5. Run Django system checks and tests:
   ```bash
   python manage.py check
   python manage.py test
   ```
   Note: current `orders/tests.py` and `support/tests.py` contain only default placeholder imports/comments, so `manage.py test` currently discovers no implemented test cases. `python manage.py check` loads URLs, which imports `support.rag` and initializes ChromaDB at `./chromadb`; run from project root and ensure ChromaDB initializes cleanly.
6. For migration changes:
   ```bash
   python manage.py makemigrations
   python manage.py migrate
   ```
   Commit migration files with model changes.

No development server auto-reload concerns beyond standard Django `runserver`; no Docker/CI/frontend build pipeline is configured.

## Project Conventions (Observed in Source)

- **Django apps**: `orders` for business/order domain; `support` for conversations, AI orchestration, tools, RAG, and staff support UI. Project config in `core`.
- **Views**: function-based views with decorators (`@login_required`, `@staff_member_required`), templates rendered via `render`, one JSON endpoint using `JsonResponse`.
- **Models**: plain `models.Model` classes, explicit foreign keys with `related_name`, `TextChoices` for status/role/event enums, timestamp fields `created_at` (`auto_now_add=True`) and `updated_at` (`auto_now=True`). Model names are used as DB/table basis (note existing `RefoundRequest` misspelling).
- **Tools**: pure functions in `support/tools.py` accepting `user_id` (plus parameters), returning dictionaries; ownership scoping in ORM filters; tool schemas in `support/agents.py` as Ollama function definitions; centralized dispatch in `execute_tool`.
- **Agents**: function-based runners returning strings; prompts as module constants; agent logs via fail-safe helpers (`log_agent_event`, `log_json_event`); allowed-tool sets defined in each runner; fixed English fallbacks.
- **RAG**: module-level Chroma client/collection; simple word-based chunker; manual ingestion function; retrieval returns joined text only.
- **Templates**: standalone HTML with inline CSS/JS for public/customer pages; `dashboard_base.html` inheritance for staff pages; no static build pipeline; external Google Fonts/Material Symbols CDN links.
- **Dependencies**: `requirements.txt` is the working dependency list (unpinned); Pipfile is incomplete (empty packages). Do not introduce mandatory Docker/Redis/PostgreSQL/cloud AI services unless deliberately changing the architecture and updating docs/dependencies.

## How to Add a New Django Model

Directly supported by Django:

1. Add/modify the model class in the appropriate `models.py` (`orders/models.py` for order domain, `support/models.py` for support domain). Follow existing patterns: explicit fields, `ForeignKey(..., on_delete=models.CASCADE, related_name=...)` if related, `TextChoices` if enumerations, timestamps if appropriate. Import `get_user_model()` for user relations if needed.
2. Create/update migrations:
   ```bash
   python manage.py makemigrations orders   # or support
   python manage.py migrate
   ```
3. Register/configure admin in the app's `admin.py` following existing patterns (`@admin.register`, `list_display`, `list_filter`, `readonly_fields`, fieldsets, permission hooks).
4. If the model is exposed to the agent, implement a tool function in `support/tools.py`, add its schema to `SUPPORT_TOOLS`/`RISK_TOOLS` in `support/agents.py`, add the name to the relevant `allowed_tools` set, and add an `execute_tool` dispatch branch. Always scope reads by authenticated `user.id` where applicable and never trust model-supplied user IDs.
5. Add tests covering model relationships, views, admin, and tool behavior (see Testing below). Fixtures are manual JSON; if you add fixture records for the new model, verify Django model labels and primary-key compatibility with existing fixture files (do not create conflicting PKs silently).

## How to Add a New Agent Tool

All steps require code changes in `support/agents.py` and `support/tools.py` (no dynamic registration/plugin system exists):

1. **Implement the Python function** in `support/tools.py`. Conventions:
   - Accept explicit arguments plus `user_id` for ownership scoping; query the ORM with `user_id`/`order__user_id` filters.
   - Return JSON-serializable dictionaries (convert `Decimal` to string, format dates as existing tools do, use `.get()` defensively where appropriate).
   - Decide error contract: existing data tools either catch `DoesNotExist` and return `{"success": False, "error": ...}` (`get_order_details`) or return placeholder fields (`check_delivery_status`). Exceptions not caught propagate to the agent loop and become `{"success": False, "error": str(exc)}` tool results.
   - Never accept a customer/user ID argument from the LLM; `execute_tool` injects `user=user`/`user.id`.
2. **Add the Ollama function schema** to `SUPPORT_TOOLS` (Mira) or `RISK_TOOLS` (risk agent) with `"type": "function"`, `"function": {"name": ..., "description": ..., "parameters": {...}}`. Include accurate required/optional fields.
3. **Add the tool name** to the corresponding `allowed_tools` set inside `run_support_agent` or `run_risk_agent`. Otherwise even a correct schema will be rejected as `Unknown tool`.
4. **Add dispatch** in `support/agents.py:execute_tool(tool_name, tool_input, user, order, conversation_messages, conversation)`. Validate required inputs; use `tool_input["..."]` consistent with existing code or explicit `.get`/validation with clear errors; pass `user.id`; add special validation if mutating/escalating behavior. Return JSON-serializable data.
5. **Update prompts** if the model should prefer/trust the tool: edit `SUPPORT_SYSTEM_PROMPT`, `MANAGER_SYSTEM_PROMPT`, or `RISK_SYSTEM_PROMPT`. The system rules also mention allowed tool behavior.
6. **Serialization**: `append_tool_result` uses `json.dumps(..., ensure_ascii=False, default=str)`; large responses increase prompt size and AgentLog volume (no truncation).
7. **Test** at multiple levels: unit-test the tool function with Django ORM test data; unit-test `execute_tool` validation/ownership; mock `ollama.chat` to test the loop/tool-call branching; optionally smoke-test with real Ollama.
8. **Document** the tool in `docs/en/tools.md` and `docs/fa/tools.md` and any prompt/architecture changes.

For tools that only the manager needs: the manager agent has no LLM tool schema/loop; it directly calls Python functions inside `run_manager_agent` before its single model call. Add such calls there if manager-context data is needed, plus logging.

## How to Update the Agent Prompt

Supported by editing constants in `support/agents.py`:

- **`SUPPORT_SYSTEM_PROMPT`** for Mira (identity, refund workflow, escalation rules, knowledge-base rules, answer style). Note existing brand inconsistencies ("CoolBreeze AC" in knowledge-base section) and prompt expectation of warranty coverage details even though the current warranty PDF lacks them.
- **`MANAGER_SYSTEM_PROMPT`** for manager decision format/rules. Current prompt label says `"CASE SUMMARY PROVIDED BY MAYA"`; update if aligning with Mira.
- **`RISK_SYSTEM_PROMPT`** for risk analyst behavior/format.

Dynamic system prompt sections inside `run_support_agent` (customer ID/order fields/application rules) and `run_risk_agent` (customer ID/rules) are f-strings in code; edit them there if needed. Manager runtime user message is assembled in `run_manager_agent`.

Guidelines:

- Keep prompt tool names aligned exactly with `SUPPORT_TOOLS`/`RISK_TOOLS` and `execute_tool`.
- If you change required workflow behavior, remember application-side validation exists only for `escalate_to_manager` (manager request patterns and refund-reason substring checks). Policies like “never approve refund” are prompt rules; if you need enforcement, implement it in code (e.g., decision parsing/status updates do not exist currently).
- After editing, verify syntax and run with real Ollama to observe tool-selection behavior; model behavior for tools is not covered by automated tests.
- Keep docs (`ai-agent.md`, `tools.md`, `configuration.md`) synchronized.

## How to Add a New Knowledge Document

The current ingestion scans all PDFs under `docs/policy/` (relative path) via `load_documents()`:

1. Add a `.pdf` file under `docs/policy/`. Only files ending exactly `.pdf` (case-sensitive `filename.endswith(".pdf")`) are processed. Other formats (`.txt`, `.md`, `.docx`) are not supported by code without extending `load_documents()`.
2. Ensure the PDF is readable/unencrypted and text-extractable with `pypdf.PdfReader` (`page.extract_text()`). PDFs are the only supported document type; scanned/image-only PDFs without text layer would extract little/no text.
3. Be aware file iteration order is `os.listdir` (not sorted), chunk IDs use the filename and zero-based chunk index (`filename_0`, `filename_1`, ...), chunk size is default 1000 approximate character count via whitespace words with no overlap, and no metadata/source/page fields are stored.
4. Rebuild/update the collection (see next section) — there is no watch/automatic ingest.
5. Verify retrieval with:
   ```bash
   python manage.py shell -c "from support.rag import search_knowledge_base; print(search_knowledge_base('your query'))"
   ```
6. Update `docs/en/rag.md` and `docs/fa/rag.md` with the document's purpose and any known content issues (note the existing `warranty_policy.pdf` content mismatch).

## How to Update or Rebuild the RAG Knowledge Base

Current code state:

- `support/rag.py:load_documents()` is the only ingestion routine and is **not** wired to any management command, view, signal, or startup hook. It uses `collection.add(documents=documents, ids=ids)` with deterministic IDs and no overwrite/reset/upsert/delete logic.
- To initially populate an empty `./chromadb` from repository root:
  ```bash
  python manage.py shell -c "from support.rag import load_documents; load_documents()"
  ```
- To update after changing/adding PDFs, re-running `load_documents()` against an existing collection can fail on duplicate IDs (existing chunks have the same IDs) and would not remove old chunks for deleted files. Directly modifying ChromaDB files by hand is not appropriate. Practical approaches require a development choice/script not currently in source:
  1. Back up/stop the app, remove or rename the `./chromadb` directory, then run `load_documents()` to rebuild all chunks from `docs/policy/` (this discards existing Chroma data; safe only if it can be regenerated and backed up).
  2. Or write a small maintenance script/management command (future implementation) that deletes the `shadrag` collection (e.g., via `client.delete_collection`) or uses `collection.upsert`/deletes stale IDs, then re-adds documents. If you add such a command, consider logging/documenting it and adding tests.
- Because `support.rag` initializes the Chroma client/collection at import, any maintenance script importing it will open `./chromadb`; run from repository root so relative paths resolve.
- Verify collection state through retrieval queries or read-only inspection of Chroma metadata; do not edit `chromadb/` files with SQLite tools. The current workspace collection has 12 chunks (`product_faq.pdf_0..3`, `refund_policy.pdf_0..3`, `warranty_policy.pdf_0..3`).

## How to Run Tests

- Django's test runner is available once dependencies are installed:
  ```bash
  python manage.py test
  python manage.py test orders
  python manage.py test support
  ```
- `orders/tests.py` and `support/tests.py` are currently default placeholders (`from django.test import TestCase` plus comment) with no test classes. There is no pytest configuration, coverage config, fixtures for tests beyond the sample fixtures, or CI workflows.
- `test_ai.py` is a standalone manual script using Ollama (`generate` with `gemma3-4b:latest`), not a test file discovered by Django's runner and not part of the app (`MODEL_NAME` is `gemma4:e2b`). It is untracked in the inspected Git workspace.
- Recommended test approach for new work:
  - Use `django.test.TestCase` and create users/products/orders/refunds/tracking directly in test setup (or `setUpTestData`) rather than depending on the shipped large fixtures (which contain cross-user refund mismatches).
  - Unit test `support/tools.py` functions for ownership scoping and return keys/errors.
  - Unit test `support/agents.py` validation helpers (`is_explicit_manager_request`, `has_customer_provided_refund_reason`) and `execute_tool` branches, mocking `ollama.chat` and manager/risk/model calls to avoid requiring a live LLM.
  - Test `/orders/` access control and `/support/chat/` behavior, including CSRF/auth edge cases; be aware `support/rag.py` initializes ChromaDB at import (tests may touch `./chromadb` unless you patch/mock module imports or set up a temporary working directory/store; the code has no environment-based test path override).
  - Fixtures are loaded in tests with `call_command("loaddata", ...)` or `fixtures = [...]` if needed; use only one locale fixture per test class and avoid PK collisions.

## How to Extend the Application

### Directly supported / straightforward additions

- New Django models/migrations/admin configurations in existing apps.
- New agent tools following the steps above (support or risk), new data helper functions, additional prompt rules/constants.
- New templates/pages/routes following existing function-view/template patterns; add links in `templates/home/index.html` or customer/staff templates.
- Additional Django management commands under an app's `management/commands/` directory (e.g., for RAG ingestion) — this requires creating the directory/command code; none exist today.
- New status choices/fields in models with migrations and admin updates; UI badges in `orders/admin.py` and templates have hardcoded mappings/branches that must be updated for new statuses.

### Requires additional implementation (not present today)

- **Environment-based configuration / `.env` support**: current settings are hardcoded; adding env parsing (`os.environ`, `.env` loader) is new work. No `.env.example` is provided today.
- **User registration/password reset/self-service account pages**: only Django admin/createsuperuser/changepassword exist.
- **Live staff conversation streaming**: frontend expects `/support/dashboard/stream/<conversation_id>/` SSE events (`done`, `user_message`, `final`, etc.) but no backend route/view exists; implementing requires a streaming view (and verifying sync/async DB handling).
- **Persisting manager decisions/refund status updates**: currently manager decision is text returned to Mira/AgentLog; no parsing or ORM writes update `RefoundRequest.status`.
- **RAG management UI/commands/reset/upsert/citations/metadata/thresholds**: not implemented; retrieval is fixed top-3 text chunks without metadata.
- **Automatic fixture/test coverage**: tests are empty; writing tests is needed.
- **Fixing known implementation limitations**:
  - Scope `orders.views.orders_detail` to `request.user` (current IDOR exposure of order details/refunds to any logged-in user).
  - Add `@login_required`/`@require_POST` and error handling to `support.views.chat`.
  - Fix `TrackingAdmin.search_fields` typo `order__trucking_number`.
  - Consider unique constraint on `Conversation(user, order)` / handle `MultipleObjectsReturned`.
  - Correct `warranty_policy.pdf` content and rebuild RAG collection.
  - Align prompt brand/identity names (`CoolBreeze` vs ShadRAG, `MAYA` vs `Mira`).
  - Review `conversation_messages` mixed dict/Ollama `Message` validation behavior and test with installed `ollama` version.
  - Consider token/context limits and AgentLog payload growth/PII handling.

## Related Documents

- [Architecture](architecture.md)
- [AI Agent](ai-agent.md)
- [Tools](tools.md)
- [RAG](rag.md)
- [Database](database.md)
- [Configuration](configuration.md)
- [Troubleshooting](troubleshooting.md)
