# ShadRAG Documentation (English)

ShadRAG is a lightweight, local-first AI customer support web application for a fictional air conditioning company. It is built with Django and SQLite, uses Ollama (`gemma4:e2b`) for local language-model inference, and uses ChromaDB for Retrieval-Augmented Generation (RAG) over PDF policy documents in `docs/policy/`.

This directory is the English documentation set. A structurally equivalent Persian set is available in [`../fa/README.md`](../fa/README.md). The project landing page is the root [`../../README.md`](../../README.md).

## Documentation Map

| Document | What it covers |
|---|---|
| [Installation](installation.md) | Ten-step local setup: clone, virtual environment, dependencies, Ollama, model pull, migrations, fixtures, server, login, testing. |
| [Architecture](architecture.md) | System architecture and Mermaid diagrams for authentication, AI agent execution, RAG retrieval, and order inquiry. |
| [Project Structure](project-structure.md) | File-by-file repository map and responsibilities. |
| [Database](database.md) | SQLite/Django models, fields, relationships, constraints, migrations, fixtures, and the separate ChromaDB store. |
| [Orders](orders.md) | `orders` app models, views, routes, admin, fixture structure, English/Persian differences, and access-control notes. |
| [AI Agent](ai-agent.md) | Mira support agent, Manager agent, Risk agent, prompts, Ollama calls, tool loops, logging, context, and failure modes. |
| [Tools](tools.md) | Complete reference for all six agent tools, schemas, return values, errors, and examples. |
| [RAG](rag.md) | PDF ingestion, chunking, ChromaDB configuration, retrieval, agent integration, knowledge-base contents, and limitations. |
| [Frontend](frontend.md) | Django templates, pages, navigation, chat JavaScript, CSRF handling, and incomplete SSE behavior. |
| [Configuration](configuration.md) | All Django settings and hardcoded application constants; confirms that no `.env` or environment-variable layer exists. |
| [Troubleshooting](troubleshooting.md) | Practical fixes for startup, dependencies, SQLite, Ollama, ChromaDB, PDF ingestion, tools, fixtures, and UI issues. |
| [Development](development.md) | Workflow, conventions, adding models/tools/prompts/policy PDFs, rebuilding the knowledge base, and running tests. |

## Quick Facts Verified From Source

- **Django project module**: `core`; root URLconf `core.urls`.
- **Apps**: `orders` and `support`.
- **Relational database**: SQLite at `BASE_DIR / "db.sqlite3"`.
- **Vector store**: `chromadb.PersistentClient(path="./chromadb")`, collection `shadrag`, `DefaultEmbeddingFunction()`, persisted vector dimension 384, 12 stored chunks (4 from each of the three policy PDFs) in the inspected workspace.
- **LLM**: `support.agents.MODEL_NAME = "gemma4:e2b"` via the `ollama` Python package's `chat()` function.
- **Agents**: `run_support_agent`, `run_manager_agent`, `run_risk_agent` in `support/agents.py`.
- **Tools**: `get_order_details`, `get_refund_history`, `check_delivery_status`, `escalate_to_manager`, `search_knowledge_base`, `get_customer_risk_profile` in `support/tools.py`.
- **Fixtures**: `orders/fixtures/orders_fixtures_en.json` and `orders/fixtures/orders_fixtures_fa.json`, each with 160 objects across `auth.user`, `orders.product`, `orders.order`, `orders.refoundrequest`, and `orders.tracking`.

## Important Implementation Notes

These points are verified behaviors or limitations that developers should know before relying on the documentation:

1. **`RefoundRequest` spelling**: the model, admin, and database table use the misspelling `RefoundRequest` / `orders_refoundrequest`, despite the view context key being `refunds`.
2. **Fixture cross-user refunds**: in both fixture files, 19 of 20 `orders.refoundrequest` records reference a `user` different from the owner of the referenced order.
3. **No documented fixture passwords**: English fixture users share one pre-hashed password whose plaintext is not documented; Persian fixture users have an unusable password marker (`!`). Use `createsuperuser` or `changepassword` to obtain a login.
4. **Manual RAG ingestion**: `support/rag.py:load_documents()` is never invoked by Django startup, views, signals, or management commands. Existing ChromaDB data is present in the workspace; rebuilding requires calling it manually after handling duplicate IDs/collection state.
5. **Knowledge-base warranty gap**: `docs/policy/warranty_policy.pdf` extracts as the refund policy text titled "Refund Policy — Knowledge Base" (same normalized word count, 559 words) rather than warranty coverage terms, despite warranty references in the agent prompt.
6. **Incomplete staff SSE endpoint**: `templates/support/conversation_detail.html` opens `EventSource('/support/dashboard/stream/<conversation_id>/')`, but `support/urls.py` defines no stream route.
7. **Access-control caveats**: `orders.views.orders_detail` loads an order by `id` without scoping to `request.user`; `support.views.chat` has no `@login_required` decorator (it does scope the order lookup to `request.user`). See [Orders](orders.md) and [Troubleshooting](troubleshooting.md).
8. **Admin search typo**: `orders/admin.py` `TrackingAdmin.search_fields` includes `order__trucking_number` alongside the correct `order__tracking_number`; searching in that admin can raise a `FieldError`.

## Related Language and Project Links

- [Persian documentation](../fa/README.md)
- [Root project README](../../README.md)
- Policy PDFs: [product_faq.pdf](../policy/product_faq.pdf), [refund_policy.pdf](../policy/refund_policy.pdf), [warranty_policy.pdf](../policy/warranty_policy.pdf)
