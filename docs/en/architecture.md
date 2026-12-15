# Architecture

This document describes the architecture actually implemented in ShadRAG's source code. It covers the Django project layout, request/response lifecycle, authentication, order retrieval, the three-agent AI workflow, tool execution, ChromaDB RAG retrieval, and Ollama communication.

## High-Level Architecture

ShadRAG is a server-rendered Django application with three cooperating layers:

1. **Web and authentication layer**: Django views, URL routing, templates, `LoginView`/`LogoutView`, login-protected order pages, staff-only support dashboard, and standard Django admin.
2. **AI orchestration layer**: `support/agents.py` defines the customer-facing support agent ("Mira"), the manager agent, and the risk analyst agent; it calls Ollama and dispatches tool calls through `support/agents.py:execute_tool`.
3. **Data and knowledge layer**:
   - **Relational data** in SQLite via Django ORM: `Product`, `Order`, `RefoundRequest`, `Tracking`, `Conversation`, `Message`, `AgentLog`, plus Django auth/admin/session tables.
   - **Vector knowledge** in ChromaDB: collection `shadrag` under `./chromadb`, built from PDFs in `docs/policy/`, queried by `support/rag.py:search_knowledge_base` and exposed to the agent through `support/tools.py:rag_knowledge`.

```mermaid
flowchart TB
    UI["Browser: Django templates + vanilla JS"]
    subgraph Core["Django project (core)"]
        URLs["core/urls.py"]
        Auth["Django auth LoginView and LogoutView"]
        Orders["orders.views and orders.admin"]
        Support["support.views and support.admin"]
        Agents["support.agents"]
        Tools["support.tools"]
        Rag["support.rag"]
        Admin["Django admin site"]
    end
    DB[("SQLite3: db.sqlite3")]
    Chroma[("ChromaDB: ./chromadb, collection shadrag")]
    PDFs["docs/policy: product_faq.pdf, refund_policy.pdf, warranty_policy.pdf"]
    LLM["Ollama local service: gemma4:e2b"]

    UI -->|"HTTP GET/POST"| URLs
    URLs --> Auth
    URLs --> Orders
    URLs --> Support
    URLs --> Admin
    Orders --> DB
    Support --> DB
    Support --> Agents
    Agents -->|"ollama.chat()"| LLM
    Agents --> Tools
    Tools --> DB
    Tools --> Rag
    Rag --> Chroma
    Rag -.->|"manual load_documents()"| PDFs
```

### Django project structure

- **Project package**: `core/` contains `settings.py`, `urls.py`, `asgi.py`, and `wsgi.py`.
- **Installed local apps**: `orders` and `support` (alongside Django's standard `admin`, `auth`, `contenttypes`, `sessions`, `messages`, and `staticfiles`).
- **Database**: `django.db.backends.sqlite3` at `BASE_DIR / "db.sqlite3"`.
- **Templates**: `TEMPLATES[0]["DIRS"] = ['templates']` (path relative to the working directory), `APP_DIRS=True`.
- **Authentication**: Django session auth; `LOGIN_URL='/login/'`, `LOGIN_REDIRECT_URL='/orders/'`, `LOGOUT_REDIRECT_URL='/login/'`.
- **Root routes** in `core/urls.py`:

| Path | Handler | Name | Access behavior |
|---|---|---|---|
| `/` | `TemplateView(template_name="home/index.html")` | `index` | Public |
| `/admin/` | `admin.site.urls` | — | Django admin staff/superuser |
| `/login/` | `auth_views.LoginView(template_name="accounts/login.html")` | `login` | Public |
| `/logout/` | `auth_views.LogoutView()` | `logout` | POST via Django logout view |
| `/orders/` | `include("orders.urls")` | — | Contains login-protected views |
| `/support/` | `include("support.urls")` | — | Chat POST, staff dashboard routes |

- **Orders routes** (`orders/urls.py`): `/orders/` → `orders_list` (`login_required`, name `orders_list`); `/orders/<int:order_id>/` → `orders_detail` (`login_required`, name `order_detail`).
- **Support routes** (`support/urls.py`): `/support/chat/<int:order_id>/` → `views.chat` (no URL name; no login decorator); `/support/dashboard/` → `views.dashboard` (`@staff_member_required`, name `dashboard`); `/support/dashboard/<int:conversation_id>/` → `views.conversation_detail` (`@staff_member_required`, name `conversation_detail`).

## Request-Response Lifecycle

For ordinary pages, Django resolves the URL, invokes a function or class-based view, queries the ORM or renders a template, and returns HTML. There is no REST framework or separate API layer. The only JSON endpoint is the chat view:

- `POST /support/chat/<order_id>/` with JSON `{"message": "..."}` and CSRF token.
- On missing message: HTTP 400 JSON `{"error": "empty message"}`.
- On success: HTTP 200 JSON `{"reply": "..."}`.

Chat execution is synchronous: the HTTP request remains open while `run_support_agent` performs Ollama calls and tool rounds. The browser displays a typing indicator after one second and disables the input until the JSON response arrives.

When Django loads the URL configuration, `core/urls.py` imports `support.urls`, which imports `support.views`, which imports `support.agents`, which imports `support.tools`, which imports `support.rag`. Importing `support.rag` immediately creates/opens the ChromaDB persistent client at `./chromadb` and gets or creates collection `shadrag`. This import-time side effect means ChromaDB initialization occurs during URL loading/server startup, not lazily on the first chat request.

## Authentication and Navigation Flow

```mermaid
flowchart TD
    Home["GET / (public home TemplateView)"]
    LoginPage["GET /login/ LoginView template accounts/login.html"]
    LoginPost["POST /login/ with username and password"]
    Orders["GET /orders/ orders_list login_required"]
    Detail["GET /orders/<order_id>/ orders_detail login_required"]
    ChatUI["order_detail.html chat panel"]
    ChatPost["POST /support/chat/<order_id>/ support.views.chat"]
    StaffCheck{"staff_member_required check"}
    Dashboard["GET /support/dashboard/ staff only"]
    Conversation["GET /support/dashboard/<conversation_id>/ staff only"]
    Admin["GET /admin/ Django admin"]
    Logout["POST /logout/ LogoutView"]

    Home --> LoginPage
    LoginPage --> LoginPost
    LoginPost -->|"valid credentials"| Orders
    LoginPost -->|"invalid credentials"| LoginPage
    LoginPost -->|"next parameter may redirect"| Detail
    Orders --> Detail
    Detail --> ChatUI
    ChatUI --> ChatPost
    Home -->|"Sign In link"| LoginPage
    Home -->|"Orders card"| Orders
    Home -->|"Support Dashboard card"| StaffCheck
    Orders --> Logout
    Detail --> Logout
    StaffCheck -->|"user.is_staff"| Dashboard
    StaffCheck -->|"not staff"| LoginPage
    Dashboard --> Conversation
    Home -->|"Admin link"| Admin
    Logout --> LoginPage
```

Key details:

- `accounts/login.html` posts username/password with `{% csrf_token %}` and a hidden `next` value; Django's default `AuthenticationForm` handles validation and error display.
- Successful login without a `next` parameter redirects to `LOGIN_REDIRECT_URL = "/orders/"`.
- `orders_list` and `orders_detail` are protected by `@login_required`, which redirects anonymous users to `/login/?next=...`.
- The home page's "Support Dashboard" link points to `{% url 'dashboard' %}` (`/support/dashboard/`), which is protected by `@staff_member_required`; non-staff authenticated users are redirected by that decorator.
- Chat is available on the order detail page after login. First chat interaction creates a `Conversation` with `Conversation.objects.get_or_create(user=request.user, order=order)`; there is no separate "new conversation" screen.
- `support.views.chat` itself lacks `@login_required` and `@require_POST`. Although the order query is scoped with `get_object_or_404(Order, id=order_id, user=request.user)`, an anonymous caller cannot satisfy that query with an `AnonymousUser` and will trigger a server error rather than a clean redirect; a GET request returns no `HttpResponse`. See [Orders](orders.md) and [Troubleshooting](troubleshooting.md).

## Order Retrieval Flow

### Customer-facing pages

- `orders.views.orders_list`: `Order.objects.filter(user=request.user)` → `orders/order_list.html`.
- `orders.views.orders_detail(request, order_id)`:
  - `order = get_object_or_404(Order, id=order_id)` — **not filtered by `request.user`**.
  - `refunds = RefoundRequest.objects.filter(order=order)`.
  - `conversation = Conversation.objects.get(user=user, order=order)`; catches `Conversation.DoesNotExist` and sets `conversation=None`, `previous_messages=[]`.
  - `previous_messages = conversation.messages.order_by("created_at")` when a conversation exists.
  - Renders `orders/order_detail.html` with `order`, `refunds`, `conversation`, `previous_messages`.

Because `orders_detail` does not scope the order by the authenticated user, any logged-in user who knows or guesses an order ID can view that order's details and its refund requests. The chat endpoint does scope the order to `request.user`, and the template's previous-message lookup filters by both `user` and `order`. This is an implementation access-control limitation, not an intended feature.

### Order inquiry sequence through the AI agent

```mermaid
sequenceDiagram
    autonumber
    participant U as Customer browser
    participant OV as orders.views.orders_detail
    participant DB as SQLite via Django ORM
    participant JS as order_detail.html JavaScript
    participant CV as support.views.chat
    participant AG as support.agents.run_support_agent
    participant TL as support.tools.get_order_details
    participant OL as Ollama gemma4:e2b

    U->>OV: GET /orders/order_id/
    OV->>DB: get_object_or_404 Order id=order_id
    OV->>DB: RefoundRequest.objects.filter order=order
    OV->>DB: Conversation.objects.get user=request.user order=order
    OV-->>U: Render order_detail.html with order refunds previous_messages
    U->>JS: Open chat panel and send question about the order
    JS->>CV: POST /support/chat/order_id/ JSON message plus CSRF token
    CV->>DB: get_object_or_404 Order id=order_id user=request.user
    CV->>DB: get_or_create Conversation user=request.user order=order
    CV->>DB: Create Message role=user
    CV->>AG: run_support_agent user order conversation
    AG->>DB: Load Conversation messages ordered by created_at
    AG->>OL: chat model=gemma4:e2b messages plus SUPPORT_TOOLS
    OL-->>AG: assistant tool_call get_order_details order_id
    AG->>TL: tools.get_order_details order_id user_id
    TL->>DB: Order.objects.get id=order_id user_id=user_id
    DB-->>TL: Order row
    TL-->>AG: success true order fields
    AG->>DB: AgentLog TOOL_CALL and TOOL_RESULT
    AG->>OL: chat with appended tool result
    OL-->>AG: final assistant text
    AG->>DB: AgentLog FINAL
    AG-->>CV: final reply text
    CV->>DB: Create Message role=assistant content=reply
    CV-->>JS: JSON reply key
    JS-->>U: Append assistant bubble to chat
```

## AI Conversation Lifecycle

1. **User message persistence**: `support.views.chat` parses the JSON body, validates `message`, resolves the order scoped by `id` and `request.user`, gets or creates the `(user, order)` conversation, and saves a `Message(role="user")`.
2. **Agent invocation**: `run_support_agent(user, order, conversation)` is called synchronously.
3. **Context loading**: The agent reloads the conversation by ID and loads all its `Message` rows ordered by `created_at`. Only `user` and `assistant` messages exist in `Message`; tool calls and tool results are not stored as `Message` rows.
4. **System context**: The system message combines the static `SUPPORT_SYSTEM_PROMPT` with a dynamic section that includes the authenticated customer ID and the current order's ID, product name, status display, amount, and tracking number.
5. **Tool loop**: Up to `MAX_SUPPORT_TOOL_ROUNDS = 8` rounds of `ollama.chat(model=MODEL_NAME, messages=[system_message, *conversation_messages], tools=SUPPORT_TOOLS)`. If the assistant returns tool calls, each is validated against `allowed_tools`, executed via `execute_tool`, logged in `AgentLog`, and appended as a `{"role": "tool", "tool_name": ..., "content": json_string}` message. The assistant's tool-call message itself is appended as the returned Ollama `Message` object. The loop continues until a final text reply is returned or the round limit is reached.
6. **Final persistence**: `support.views.chat` saves the returned reply as a `Message(role="assistant")` and responds with `JsonResponse({"reply": reply})`. If the model/loop returns a fallback text, that fallback is also saved as the assistant message.
7. **Staff inspection**: `AgentLog` rows record support requests/responses, tool calls/results, manager and risk agent activity, and final replies. Staff can view them in `/support/dashboard/<conversation_id>/` and Django admin. Agent logs include serialized conversation/model-request payloads, so they may include conversation content.

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant V as support.views.chat
    participant DB as SQLite via Django ORM
    participant A as support.agents.run_support_agent
    participant T as support.agents.execute_tool
    participant TL as support.tools
    participant R as support.rag
    participant C as ChromaDB collection shadrag
    participant O as Ollama gemma4:e2b

    B->>V: POST /support/chat/order_id/ JSON message
    V->>DB: get_object_or_404 Order id=order_id user=request.user
    V->>DB: get_or_create Conversation user and order
    V->>DB: create Message role=user
    V->>A: run_support_agent user order conversation
    A->>DB: load Message rows ordered created_at
    loop up to MAX_SUPPORT_TOOL_ROUNDS = 8
        A->>O: chat model gemma4:e2b messages and SUPPORT_TOOLS
        O-->>A: assistant message with or without tool_calls
        alt no tool_calls
            A->>DB: AgentLog FINAL
            A-->>V: assistant content or fallback text
        else tool_calls present
            A->>A: append assistant tool-call message
            loop each tool call sequentially
                A->>T: execute_tool tool_name tool_input user order conversation
                alt search_knowledge_base
                    T->>TL: rag_knowledge query
                    TL->>R: search_knowledge_base query
                    R->>C: collection.query query_texts=[query] n_results=3
                    C-->>R: documents
                    R-->>T: top chunks joined or no-info string
                else data tools
                    T->>TL: call tool function with user_id
                    TL->>DB: scoped ORM query
                    DB-->>TL: model data
                    TL-->>T: result dictionary
                end
                T-->>A: tool result
                A->>DB: AgentLog TOOL_CALL and TOOL_RESULT
                A->>A: append role=tool message
            end
        end
    end
    A-->>V: final reply or max-round fallback
    V->>DB: create Message role=assistant
    V-->>B: JSON reply
```

### Escalation, manager, and risk flow

`escalate_to_manager` is one of Mira's support tools. Validation in `execute_tool` requires:

1. `order` and `conversation_messages` were passed to `execute_tool`.
2. Either the user messages explicitly request a manager/human (matched by `is_explicit_manager_request` patterns in English and Persian), or the `customer_reason` argument passes `has_customer_provided_refund_reason`: normalized reason length at least 5 characters, no generic-refusal phrase from the hardcoded list, and the reason appears as a substring in at least one user message.

If validation fails, `execute_tool` returns a structured blocked result (`success: False`, `escalation_blocked: True`, `reason`, `message`) to the model; no manager agent runs. If validation passes, `run_manager_agent(case_summary, user, order, conversation)` runs:

- Directly calls `tools.get_order_details` and `tools.get_refund_history` as Python functions (not through the support tool loop) and logs the loaded data.
- Calls `run_risk_agent(user, case_summary, conversation)`.
- The risk agent uses only the `get_customer_risk_profile` risk tool in its own Ollama tool loop (`MAX_RISK_TOOL_ROUNDS = 4`) and returns a structured text report.
- The manager agent then calls Ollama once with `MANAGER_SYSTEM_PROMPT` and the assembled case/risk context, without `tools`, and returns a textual decision such as `APPROVE_REFUND` or `REQUEST_CUSTOMER_INFORMATION`.
- The manager result is logged as `AgentLog` event type `MANAGER` and returned as the tool result to Mira. There is no code parsing the manager decision or updating `RefoundRequest.status`; agent execution is read-only with respect to order/refund/tracking business tables, writing only conversation/message/agent-log records.

## Tool Execution Lifecycle

`support/agents.py:execute_tool(tool_name, tool_input, user, order=None, conversation=None, conversation_messages=None)` is the single dispatch point for LLM tool calls:

1. Raises `ValueError("Authenticated customer is required.")` if `user is None`.
2. Dispatches by exact tool name:
   - `get_order_details` → `tools.get_order_details(tool_input["order_id"], user.id)`
   - `get_refund_history` → `tools.get_refund_history(user.id)`
   - `check_delivery_status` → `tools.check_delivery_status(tool_input["tracking_number"], user.id)`
   - `search_knowledge_base` → `tools.rag_knowledge(tool_input["query"])`
   - `get_customer_risk_profile` → `tools.get_customer_risk_profile(user.id)`
   - `escalate_to_manager` → validation then `run_manager_agent(...)`
   - Unknown name → `ValueError(f"Unknown tool: {tool_name}")`
3. In `run_support_agent` and `run_risk_agent`, tool calls are first checked against a per-agent `allowed_tools` set. Support allows the five domain tools; risk allows only `get_customer_risk_profile`. Exceptions raised during dispatch are caught inside the loop, converted into `{"success": False, "error": str(exc)}` tool results, logged, and returned to the model so the loop can continue.

Direct `execute_tool` calls are not automatically safe against missing required keys: functions index `tool_input["..."]` directly, so `KeyError`/validation errors are handled by the caller loops as error tool results. All data lookups filter by `user_id`/`order.user_id`, so the agent cannot fetch another customer's order, refunds, delivery, or risk profile through these tools (even though the HTML order detail view has the separate access-control gap noted above).

## RAG Retrieval Lifecycle

RAG is split into two phases: manual ingestion and runtime retrieval.

**Ingestion (`load_documents`, manual):**

1. Reads `docs_path = "docs/policy/"` with `os.listdir`.
2. For each `.pdf`, creates `pypdf.PdfReader`, concatenates `page.extract_text()` across pages into `raw_text`, then chunks with `chunk_text(raw_text, size=1000)`.
3. IDs are generated as `f"{filename}_{i}"` per chunk; documents and IDs are passed to `collection.add(documents=documents, ids=ids)`.
4. No metadata (source filename, page, category) is stored by the code, and no reset/upsert/duplicate handling exists. The function is never called automatically by the application.

**Runtime retrieval (`search_knowledge_base`):**

1. `search_knowledge_base` is imported into `support/tools.py` from `support/rag.py`.
2. The support agent calls `search_knowledge_base` through `execute_tool`; the wrapper `tools.rag_knowledge(query)` returns `{"result": search_knowledge_base(query)}`.
3. `rag.search_knowledge_base(query)` calls `collection.query(query_texts=[query], n_results=3)` on ChromaDB collection `shadrag`.
4. If `results["documents"][0]` is empty, it returns `"No relevant information found in company documents."`; otherwise it joins the returned chunks with `"\n\n"`.
5. The result string is JSON-serialized as the tool message content and sent back to Ollama in the next loop round. There are no similarity thresholds, metadata filters, score reporting, citations, or deduplication in code.

```mermaid
sequenceDiagram
    autonumber
    participant U as Customer
    participant AG as Mira support agent
    participant OL as Ollama gemma4:e2b
    participant T as support.tools.rag_knowledge
    participant R as support.rag.search_knowledge_base
    participant C as ChromaDB collection shadrag

    U->>AG: Question about policies refunds warranty or product FAQ
    AG->>OL: chat with SUPPORT_TOOLS
    OL-->>AG: tool_call search_knowledge_base query
    AG->>T: execute_tool search_knowledge_base tool_input
    T->>R: search_knowledge_base query
    R->>C: collection.query query_texts=[query] n_results=3
    C-->>R: results with documents[0]
    alt documents empty
        R-->>T: No relevant information found in company documents.
    else chunks returned
        R-->>T: top 3 chunks joined by two newlines
    end
    T-->>AG: result key containing text
    AG->>OL: chat with appended role=tool result
    OL-->>AG: customer-facing assistant answer
    AG-->>U: reply returned through support.views.chat and saved as Message
```

### ChromaDB storage details verified from persisted files

- Client: `chromadb.PersistentClient(path="./chromadb")`.
- Embedding function: `DefaultEmbeddingFunction()` from `chromadb.utils.embedding_functions` (ChromaDB's built-in default; no model name is specified in ShadRAG code).
- Collection: `shadrag`, created via `get_or_create_collection(name="shadrag", embedding_function=embedding_fn)`.
- Persisted state inspected read-only in the workspace:
  - Chroma SQLite database: `chromadb/chroma.sqlite3`.
  - Collection `shadrag` with vector dimension `384`; collection schema records the known default embedding function and HNSW space `l2` with `ef_construction=100`, `max_neighbors=16`, `ef_search=100`, `batch_size=100`.
  - 12 embeddings with IDs `product_faq.pdf_0` … `product_faq.pdf_3`, `refund_policy.pdf_0` … `refund_policy.pdf_3`, `warranty_policy.pdf_0` … `warranty_policy.pdf_3`.
  - Stored metadata key is only `chroma:document` (the chunk text); no source/category/page metadata custom fields exist.

## LLM Communication Through Ollama

- `support/agents.py` imports `from ollama import chat` and calls `chat(model=MODEL_NAME, messages=..., tools=...)` without host, streaming, temperature, seed, or other options.
- `MODEL_NAME = "gemma4:e2b"` is the application model. Manager agent calls `chat` without `tools`; support and risk loops pass their tool lists.
- Ollama's Python client is not given a custom host/port in code; ShadRAG does not read environment variables for Ollama configuration. The installed `ollama` client's default local connection behavior applies.
- No async/streaming LLM calls are used in the Django request path. Responses are non-streaming `ChatResponse` objects; the code reads `response.message.tool_calls` and `response.message.content`.
- Errors from `chat()` are caught in both loops:
  - Support agent returns a fixed apology string and logs `support_model_error`.
  - Risk agent returns an `INSUFFICIENT DATA` text report and logs `risk_model_error`.
  - Manager agent logs `manager_agent_error` and re-raises; the support tool loop catches the resulting exception and returns an error tool result to Mira.

## Database Responsibilities

### Relational database (SQLite via Django ORM)

- **Business tables**: `Product`, `Order`, `RefoundRequest`, `Tracking` (orders app); `Conversation`, `Message`, `AgentLog` (support app).
- **Identity/session/admin**: Django auth user/group/permission tables, sessions, admin log, content types, and migrations table.
- **Write paths in normal web usage**:
  - `support.views.chat` writes `Conversation` (first use), user `Message`, assistant `Message`, and via agents writes `AgentLog` rows.
  - Staff/admin actions can modify business data through Django admin.
- **Read paths**:
  - Orders pages read `Order`, `RefoundRequest`, `Conversation`, `Message`.
  - Agent tools read `Order`, `RefoundRequest`, `Tracking` filtered by `user_id`.
  - Agent loops log request/response/tool data into `AgentLog`.
- **No schema constraint** enforces a unique `Conversation` per `(user, order)`, no uniqueness on `Order.tracking_number`, and no constraint that `RefoundRequest.user` matches `Order.user`; views rely on `get_or_create` / `get` semantics instead.

### Vector database (ChromaDB)

- ChromaDB stores only document chunks and their embeddings/IDs for the RAG collection, not orders or customer records.
- Data lives separately under `./chromadb/` (`chroma.sqlite3` plus segment files). Result chunks are returned as plain text to the agent; they are not linked back to SQLite rows.
- Business tool data and RAG policy text reach the model through the same message transcript as serialized tool results, but they come from different stores and serve different purposes: SQLite provides sourced customer-specific records, while ChromaDB provides general company policy/product knowledge.

## Related Documents

- [Database](database.md)
- [Orders](orders.md)
- [AI Agent](ai-agent.md)
- [Tools](tools.md)
- [RAG](rag.md)
- [Configuration](configuration.md)
