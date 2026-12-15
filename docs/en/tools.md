# Tools

ShadRAG exposes Python tool functions to its LLM agents through Ollama's tool-calling mechanism. Tool schemas are defined in `support/agents.py` (`SUPPORT_TOOLS` and `RISK_TOOLS`) and dispatched centrally by `support.agents.execute_tool`; implementations live in `support/tools.py` (with retrieval delegated to `support/rag.py`).

There are **six tools** in total:

- Five tools in `SUPPORT_TOOLS` for Mira: `get_order_details`, `get_refund_history`, `check_delivery_status`, `escalate_to_manager`, `search_knowledge_base`.
- One tool in `RISK_TOOLS` for the risk agent: `get_customer_risk_profile`.

## How Tool Calls Execute

1. `run_support_agent` calls `ollama.chat(..., tools=SUPPORT_TOOLS)` for up to 8 rounds; `run_risk_agent` calls it with `tools=RISK_TOOLS` for up to 4 rounds.
2. When the response contains `response.message.tool_calls`, the agent appends the assistant message to its local history and iterates each tool call sequentially.
3. Each call is checked against the agent's `allowed_tools` set:
   - Support: `get_order_details`, `get_refund_history`, `check_delivery_status`, `escalate_to_manager`, `search_knowledge_base`.
   - Risk: only `get_customer_risk_profile`.
4. `execute_tool(tool_name, tool_input, user, order, conversation_messages, conversation)`:
   - Raises `ValueError("Authenticated customer is required.")` if `user is None`.
   - Defaults `tool_input = tool_input or {}`.
   - Dispatches by name; injects `user_id=user.id` from the authenticated Django user, never from model-provided input.
   - Unknown names raise `ValueError(f"Unknown tool: {tool_name}")`.
5. The returned Python object is serialized with `json.dumps(result, ensure_ascii=False, default=str)` and appended as `{"role": "tool", "tool_name": tool_name, "content": serialized_string}` for the next Ollama round.
6. In the agent loops, schema/validation/runtime exceptions are caught and converted into `{"success": False, "error": str(error)}` tool results so the model can respond or retry. Tool calls and results are logged in `AgentLog` (`TOOL_CALL` / `TOOL_RESULT`).

JSON schemas use all required keys listed below; there are no optional parameters in any tool schema. `get_refund_history` and `get_customer_risk_profile` take an empty argument object (`required: []`).

---

## 1. `get_order_details`

**Source:** implemented in `support/tools.py:get_order_details(order_id, user_id)`, dispatched by `execute_tool`; schema in `SUPPORT_TOOLS`.

**Description (exact from schema):**

> Retrieve order details for the authenticated customer. Use this whenever order information is required.

**Purpose:** Read a single order owned by the authenticated customer and return fields needed for order-status/order-info questions. It enforces ownership by querying both `id` and `user_id`; it returns only `order.product_name`, not the related `Product` model details.

### Input Schema

```json
{
  "type": "object",
  "properties": {
    "order_id": {
      "type": "integer",
      "description": "Order ID"
    }
  },
  "required": ["order_id"]
}
```

**Parameters:**

| Name | Type | Required | Description |
|---|---|---|---|
| `order_id` | integer | Yes | ID of the order to retrieve. `user_id` is injected by `execute_tool` from `user.id`, not supplied by the model. |

### Return Structure

On success:

```json
{
  "success": true,
  "order_id": 12,
  "product_name": "Example Split AC 1.5 Ton",
  "amount": "1250.00",
  "status": "dispatched",
  "carrier": "Example Carrier",
  "tracking_number": "TRK2612000042",
  "delivery_address": "Sample delivery address",
  "ordered_on": "01 Dec 2026",
  "days_since_order": 14
}
```

| Key | Source/notes |
|---|---|
| `success` | `True` on found order. |
| `order_id` | `order.id` (int). |
| `product_name` | `order.product_name` string. |
| `amount` | `str(order.amount)` (Python string representation of Decimal, e.g. `"1250.00"`). |
| `status` | Raw `order.status` value (e.g., `"pending"`, `"dispatched"`, `"delivered"`, `"cancelled"`), not the display label. |
| `carrier` | `order.carrier` (may be `null`). |
| `tracking_number` | `order.tracking_number`. |
| `delivery_address` | `order.delivery` (may be `null`). |
| `ordered_on` | `order.created_at.strftime("%d %b %Y")` (English month abbreviation regardless of locale). |
| `days_since_order` | `(timezone.now() - order.created_at).days` integer. |

### Execution Logic

```python
try:
    order = Order.objects.get(id=order_id, user_id=user_id)
    return { ...fields above... }
except Order.DoesNotExist:
    return {
        "success": False,
        "error": "Order not found or does not belong to this customer.",
    }
```

### Error Behavior

- **Order missing or owned by another user**: `Order.DoesNotExist` is caught and returns the dictionary shown below with `success: false`; the tool does not distinguish “nonexistent” from “not yours.”
- **Missing `order_id` in tool arguments**: `execute_tool` evaluates `tool_input["order_id"]` before calling the function, raising `KeyError`; the agent loop catches it and passes `{"success": False, "error": "'order_id'"}` (string form of the exception) back to the model.
- **Invalid `order_id` type/value**: if a non-numeric string or invalid value reaches Django's `get()`, `ValueError`/`TypeError` propagates to the agent loop and is returned as an error tool result; not caught inside `get_order_details`.
- **Database errors** are not caught inside the function and propagate to the loop.

### Example Invocation and Output

Model function call:

```json
{
  "name": "get_order_details",
  "arguments": {"order_id": 12}
}
```

`execute_tool` invokes `tools.get_order_details(order_id=12, user_id=<authenticated user id>)`.

Not-found output:

```json
{
  "success": false,
  "error": "Order not found or does not belong to this customer."
}
```

---

## 2. `get_refund_history`

**Source:** implemented in `support/tools.py:get_refund_history(user_id)`, dispatched by `execute_tool`; schema in `SUPPORT_TOOLS`.

**Description (exact from schema):**

> Retrieve refund requests and their statuses for the authenticated customer.

**Purpose:** Return the authenticated customer's `RefoundRequest` rows, newest first, with order ID, product name, description, status, requested date, and a fixed `rejection_reason_available: False` flag.

### Input Schema

```json
{
  "type": "object",
  "properties": {},
  "required": []
}
```

**Parameters:** None. The model sends an empty arguments object (or `{}`). `user_id` is injected from `user.id`.

### Return Structure

```json
{
  "user_id": 12,
  "total_refund_requests": 1,
  "history": [
    {
      "order_id": 12,
      "product": "Example Split AC 1.5 Ton",
      "description": "Sample customer-provided refund reason.",
      "status": "pending",
      "requested_on": "02 Dec 2026",
      "rejection_reason_available": false
    }
  ]
}
```

| Key | Notes |
|---|---|
| `user_id` | `user.id`. |
| `total_refund_requests` | `len(history)` for this query. |
| `history` | List ordered by `-created_at`. Each entry: `order_id` (`refund.order.id`), `product` (`refund.order.product_name`), `description` (`refund.description`), `status` (raw status value: `pending`/`approved`/`delivered`/`denied`/`cancelled`), `requested_on` (`created_at.strftime("%d %b %Y")`), `rejection_reason_available` always `False` (comment in source notes the model has no separate rejection-reason field). |

Even when the user has no refund requests, the return shape is:

```json
{"user_id": 12, "total_refund_requests": 0, "history": []}
```

### Execution Logic

```python
refunds = (
    RefoundRequest.objects
    .filter(user_id=user_id)
    .select_related("order")
    .order_by("-created_at")
)
# build history entries for each refund
return {"user_id": user_id, "total_refund_requests": len(history), "history": history}
```

### Error Behavior

- No argument-related `KeyError` is possible from the tool itself (no arguments read).
- Database exceptions propagate to the agent loop and become `{"success": False, "error": ...}` tool results.
- **Data caveat**: filtering is by `RefoundRequest.user_id` only; it does not check `refund.order.user_id`. Because 19/20 refund records in both shipped fixtures link to an order owned by a different fixture user, tool results for fixture users can include another customer's order ID and product name. This is a fixture/data-model integrity issue documented in [Orders](orders.md) and [Database](database.md).

### Example Invocation and Output

Model function call:

```json
{
  "name": "get_refund_history",
  "arguments": {}
}
```

Output when no records exist:

```json
{"user_id": 12, "total_refund_requests": 0, "history": []}
```

---

## 3. `check_delivery_status`

**Source:** implemented in `support/tools.py:check_delivery_status(tracking_number, user_id)`, dispatched by `execute_tool`; schema in `SUPPORT_TOOLS`.

**Description (exact from schema):**

> Retrieve shipment tracking information for the authenticated customer's order.

**Purpose:** Look up the most recent `Tracking` row for an order with the given tracking number that belongs to the authenticated customer, and return its last status, location, age, estimated delivery, and delay reason.

### Input Schema

```json
{
  "type": "object",
  "properties": {
    "tracking_number": {
      "type": "string",
      "description": "Shipment tracking number"
    }
  },
  "required": ["tracking_number"]
}
```

**Parameters:**

| Name | Type | Required | Description |
|---|---|---|---|
| `tracking_number` | string | Yes | Order tracking number to look up. `user_id` is injected from `user.id`. |

### Return Structure

When found:

```json
{
  "success": true,
  "status": "in_transit",
  "last_location": "Sorting Center",
  "last_update": "3 days ago",
  "estimated_delivery": "2026-12-20 14:30",
  "delay_reason": "N/A"
}
```

| Key | Notes |
|---|---|
| `success` | `True` if a tracking row is found. |
| `status` | `tracking.status or "N/A"` — raw choice value, not display label. |
| `last_location` | `tracking.location or "N/A"`. |
| `last_update` | `f"{(timezone.now() - tracking.created_at).days} days ago"` when `created_at` exists (otherwise `"N/A"`). This is based on the tracking row creation timestamp, not a separate event timestamp field. |
| `estimated_delivery` | `timezone.localtime(tracking.estimated_delivery).strftime("%Y-%m-%d %H:%M")` when present, otherwise `"N/A"`. |
| `delay_reason` | `tracking.delay_reason or "N/A"`. |

When not found (note there is no `error` key, only `success: false` and placeholders):

```json
{
  "success": false,
  "status": "N/A",
  "last_location": "N/A",
  "last_update": "N/A",
  "estimated_delivery": "N/A",
  "delay_reason": "N/A"
}
```

### Execution Logic

```python
tracking = (
    Tracking.objects
    .filter(
        order__tracking_number=tracking_number,
        order__user_id=user_id,
    )
    .order_by("-created_at")
    .first()
)
if not tracking:
    return { ...placeholder dict... }
return { ...tracking fields... }
```

Because `Tracking` allows multiple rows per order, `order_by("-created_at").first()` picks the newest row. Ownership is enforced through `order__user_id=user_id`.

### Error Behavior

- Missing `tracking_number` in arguments raises `KeyError` in `execute_tool` (`tool_input["tracking_number"]`), caught by the agent loop and sent to the model as an error tool result.
- No matching tracking row for this user returns the non-error placeholder dictionary above (`success: false`); the model can tell the user tracking was not found.
- Database/ORM exceptions propagate to the loop and are converted to error tool results.

### Example Invocation and Output

```json
{
  "name": "check_delivery_status",
  "arguments": {"tracking_number": "TRK2612000042"}
}
```

Found example: see success JSON above. Not-found example: see placeholder JSON above.

---

## 4. `search_knowledge_base`

**Source:** schema in `SUPPORT_TOOLS`; dispatch calls `support/tools.py:rag_knowledge(query)`, which calls `support/rag.py:search_knowledge_base(query)`.

**Description (exact from schema):**

> Search the ShadRAG knowledge base for accurate information from ShadRAG AC company documents, including refund policy, warranty policy, warranty coverage, warranty claims, refund eligibility, and product FAQs. Use this tool whenever the customer asks about company policies, warranty conditions, product specifications, product features, or general product information that requires company documentation. Do not guess or answer policy-related questions from memory.

**Purpose:** Perform a ChromaDB vector similarity query over the `shadrag` collection built from `docs/policy/*.pdf` and return the top 3 matching chunks as plain text.

### Input Schema

```json
{
  "type": "object",
  "properties": {
    "query": {
      "type": "string",
      "description": "A specific natural-language search query. Include the customer's actual question and relevant details. For example: 'What is covered under the ShadRAG AC standard warranty?'"
    }
  },
  "required": ["query"]
}
```

**Parameters:**

| Name | Type | Required | Description |
|---|---|---|---|
| `query` | string | Yes | Natural-language search text passed directly to ChromaDB `collection.query(query_texts=[query], n_results=3)`. |

### Return Structure

`search_knowledge_base(query)` in `support/rag.py` returns a string. The tool wrapper `rag_knowledge(query)` wraps it in a dictionary under `result`:

```json
{
  "result": "Chunk 1 text...\n\nChunk 2 text...\n\nChunk 3 text..."
}
```

When no documents are returned:

```json
{
  "result": "No relevant information found in company documents."
}
```

There are no scores, source filenames, page numbers, or metadata fields in the return value.

### Execution Logic

- `tools.rag_knowledge(query)` → `{"result": search_knowledge_base(query)}`.
- `rag.search_knowledge_base(query)` runs `collection.query(query_texts=[query], n_results=3)` and joins `results["documents"][0]` with `"\n\n"`, or returns the no-information string if the document list is empty.
- ChromaDB collection/embedding function initialization happens at `support.rag` import time: `PersistentClient(path="./chromadb")`, `DefaultEmbeddingFunction()`, `get_or_create_collection(name="shadrag", ...)`.

### Error Behavior

- Missing `query` in arguments raises `KeyError` in `execute_tool` (`tool_input["query"]`), caught by the agent loop and returned to the model as an error tool result.
- No similarity result returns the success-shaped dictionary with the `"No relevant information found in company documents."` string; it is not marked with `success: false`.
- ChromaDB query/embedding exceptions are not caught in `rag.py`; they propagate through `rag_knowledge` to the agent loop, which converts them to `{"success": False, "error": str(exc)}` and logs `tool_execution_exception`.
- Runtime dependency on a populated and compatible `./chromadb` collection; see [RAG](rag.md) and [Troubleshooting](troubleshooting.md).

### Example Invocation and Output

```json
{
  "name": "search_knowledge_base",
  "arguments": {"query": "What is the standard refund window?"}
}
```

Output (illustrative concatenated chunk text based on the policy PDFs):

```json
{
  "result": "Refund Policy — Knowledge Base ... Standard Refund Period ... within 30 days of delivery ...\n\n..."
}
```

---

## 5. `escalate_to_manager`

**Source:** schema in `SUPPORT_TOOLS`; dispatch branch in `support.agents.execute_tool` validates and calls `run_manager_agent` (`support/agents.py`).

**Description (exact from schema):**

> Escalate a complete customer case to the senior AI manager. For refund requests, the customer's specific reason must be collected first. A generic request for a refund is NOT a refund reason. Include the customer's actual reason in customer_reason. The application validates that the reason was actually provided by the customer. An explicit request to speak with a manager is an exception.

**Purpose:** Allow Mira to request a managerial decision for a customer case. The application independently validates that escalation is permitted before running the manager agent, which in turn runs the risk agent and returns a textual decision.

### Input Schema

```json
{
  "type": "object",
  "properties": {
    "case_summary": {
      "type": "string",
      "description": "Complete customer support case summary."
    },
    "customer_reason": {
      "type": "string",
      "description": "The customer's actual reason for requesting a refund, using their own words. Do not invent it. Use an empty string if no reason was provided."
    }
  },
  "required": ["case_summary", "customer_reason"]
}
```

**Parameters:**

| Name | Type | Required | Description |
|---|---|---|---|
| `case_summary` | string | Yes in schema | Full case summary passed to the manager agent's prompt. `execute_tool` reads it with `.get("case_summary", "")`, so an omitted key becomes an empty string rather than a `KeyError`. |
| `customer_reason` | string | Yes in schema | Claimed customer reason, validated against the conversation; may be empty when the customer did not provide one. Read with `.get(..., "")`. |

### Validation Before Escalation

`execute_tool` requires `order` and `conversation_messages` arguments to be present; if `order is None` it raises `ValueError("Order is required for escalation.")`, and if `conversation_messages is None` it raises `ValueError("Conversation context is required.")`. The support loop always passes both. Validation then computes:

1. `explicit_manager_request = is_explicit_manager_request(conversation_messages)`:
   - Iterates user-role messages in `conversation_messages`, normalizes text (`lower().strip()`, collapses whitespace), and matches any of the hardcoded English/Persian regex/substring patterns in `is_explicit_manager_request`: `\bmanager\b`, `\bsupervisor\b`, `\bhuman support\b`, `\bhuman agent\b`, `\breal person\b`, `\bspeak to a person\b`, `\btalk to a person\b`, `\bspeak with someone\b`, `\btalk to someone\b`, `\bmanager please\b`, `\bcall your manager\b`, and Persian phrases including `مدیر`, `سرپرست`, `اپراتور انسانی`, `پشتیبان انسانی`, `مسئول پشتیبانی`.
   - It scans the whole conversation history, not only the latest message.
2. `valid_customer_reason = has_customer_provided_refund_reason(conversation_messages, customer_reason)`:
   - Returns `False` if the normalized `customer_reason` is empty or shorter than 5 characters.
   - Returns `False` if the normalized `customer_reason` contains any entry from the hardcoded generic-request list: `"i want a refund"`, `"i wanna refund"`, `"i want my money back"`, `"i wanna get refund"`, `"give me my money"`, `"get my money"`, `"refund my money"`, `"i need a refund"`, `"i want to return it"`, `"give me refund"`, `"refund please"`, `"پولم رو پس بده"`, `"پولم را پس بده"`, `"میخوام پولم رو پس بگیرم"`, `"می خواهم پولم را پس بگیرم"`, `"درخواست بازپرداخت دارم"`. This is a substring check (`generic in reason_norm`), so a specific reason that also contains a generic phrase is rejected.
   - Returns `True` only if the normalized reason appears as a substring in at least one normalized user message from the conversation.

If neither condition holds, `execute_tool` returns the following blocked result **without running the manager agent**:

```json
{
  "success": false,
  "escalation_blocked": true,
  "reason": "CUSTOMER_REFUND_REASON_REQUIRED",
  "message": "Manager escalation was blocked because the customer has not provided a specific refund reason. Ask the customer why they want a refund. Do not call the manager again until the customer provides a specific reason."
}
```

If allowed, `execute_tool` calls:

```python
return run_manager_agent(
    case_summary=case_summary,
    user=user,
    order=order,
    conversation=conversation,
)
```

Note: `customer_reason` is validated but is **not** passed as a separate argument to `run_manager_agent`; only `case_summary` is passed. The model is instructed to include the customer's actual reason in `case_summary`.

### Return Structure

On blocked escalation, the structured dictionary above is returned.

On allowed escalation, the return value is the raw string produced by `run_manager_agent`: a manager-agent report expected by its prompt to contain fields such as Decision, Case Assessment, Reason, Instructions for Mira, and Customer Message Guidance. The source does not parse this string into a JSON schema or enum; it is serialized as JSON string content in the tool message. Example allowed output (illustrative formatting):

```text
Decision: REQUEST_CUSTOMER_INFORMATION

Case Assessment:
...

Reason:
...

Instructions for Mira:
...

Customer Message Guidance:
...
```

No business record is modified by this tool: the manager's decision is logged in `AgentLog` (`event_type="manager"`), returned to Mira, and not written to `RefoundRequest.status`.

### Manager and Risk Agent Internals Triggered by This Tool

- `run_manager_agent` logs manager events, calls `tools.get_order_details(order_id=order.id, user_id=user.id)` and `tools.get_refund_history(user_id=user.id)` directly as Python calls (logging their payloads), then calls `run_risk_agent(user, case_summary, conversation)`.
- `run_risk_agent` runs a separate Ollama tool loop (up to `MAX_RISK_TOOL_ROUNDS = 4`) restricted to `get_customer_risk_profile`, logs risk events, and returns a Risk Level report string.
- The manager agent calls Ollama once with `MANAGER_SYSTEM_PROMPT` and assembled case/order/refund/risk data, without `tools`. Its prompt mentions "CASE SUMMARY PROVIDED BY MAYA" (inconsistent with the support agent identity "Mira" elsewhere).
- If the manager agent's Ollama call raises, the exception is logged (`manager_agent_error`) and re-raised; the support agent's tool loop catches it and returns an error tool result to Mira.

### Error Behavior

- `order is None` → `ValueError("Order is required for escalation.")` → caught by agent loop → error tool result.
- `conversation_messages is None` → `ValueError("Conversation context is required.")` → caught by agent loop → error tool result.
- Validation failure → blocked dictionary (not an exception; the model is told to ask for a reason).
- Manager/model failure → re-raised and caught by the support loop as `{"success": False, "error": str(error)}`; `AgentLog` records the manager error.
- `run_manager_agent` order/refund lookups could themselves return error dictionaries/log failures; manager prompt receives whatever those calls produced.

### Example Invocation and Output

Model function call (after customer explicitly asks for a manager or provides a specific reason that matches their message):

```json
{
  "name": "escalate_to_manager",
  "arguments": {
    "case_summary": "Customer reports delivered split AC is not cooling and requests a refund.",
    "customer_reason": "The unit stopped cooling two days after delivery."
  }
}
```

Allowed output is the manager agent's text report; blocked output is the `CUSTOMER_REFUND_REASON_REQUIRED` dictionary shown above.

---

## 6. `get_customer_risk_profile`

**Source:** implemented in `support/tools.py:get_customer_risk_profile(user_id)`, dispatched by `execute_tool`; schema in `RISK_TOOLS`.

**Description (exact from schema):**

> Retrieve verified order and refund statistics for the authenticated customer. Must be called before making a risk assessment.

**Purpose:** Give the risk agent factual counts of orders, refund requests, recent 90-day refund requests, per-status refund counts, and a refund-request-to-order ratio for the authenticated user. It is only included in `RISK_TOOLS` and the risk agent's `allowed_tools` set; Mira's support tool loop does not permit it.

### Input Schema

```json
{
  "type": "object",
  "properties": {},
  "required": []
}
```

**Parameters:** None (`{}`). `user_id` is injected from `user.id` by `execute_tool`.

### Return Structure

```json
{
  "user_id": 12,
  "total_orders": 7,
  "total_refund_requests": 1,
  "recent_90_days_refund_requests": 1,
  "refund_requests_by_status": {
    "denied": 0,
    "pending": 1,
    "approved": 0,
    "delivered": 0,
    "cancelled": 0
  },
  "refund_request_to_order_ratio": 0.14,
  "important_note": "The ratio represents refund requests divided by orders. It does not represent successfully processed refunds. Denied requests must not be interpreted as successful refunds."
}
```

Field semantics verified from code:

- `total_orders`: `Order.objects.filter(user_id=user_id).count()`.
- `total_refund_requests`: `RefoundRequest.objects.filter(user_id=user_id).count()`.
- `recent_90_days_refund_requests`: refunds with `created_at >= timezone.now() - timedelta(days=90)`, any status.
- `refund_requests_by_status`: five separate counts for `denied`, `pending`, `approved`, `delivered`, `cancelled`.
- `refund_request_to_order_ratio`: `round(total_refund_requests / total_orders, 2)` when `total_orders` is nonzero, otherwise integer `0`.
- `important_note`: constant explanatory string shown above.

### Execution Logic

```python
refunds = RefoundRequest.objects.filter(user_id=user_id)
orders = Order.objects.filter(user_id=user_id)
now = timezone.now()
recent_refunds = refunds.filter(created_at__gte=now - timedelta(days=90)).count()
# separate counts per status...
# conditional ratio...
return { ...keys above... }
```

### Error Behavior

- No input arguments to validate; missing/extra arguments do not raise inside the tool.
- Database exceptions propagate to the risk agent tool loop and are returned there as `{"success": False, "error": ...}` tool results with `risk_tool_execution_exception` logging.
- Access is scoped by `user_id` from the authenticated user. There is no HTTP endpoint exposing this directly; it is only reached through the risk agent's tool loop (and `execute_tool` if called from Python code with a user).
- Because counts filter `RefoundRequest.user_id`, fixture refund records with mismatched order owners still count toward the `RefoundRequest.user` customer's statistics.

### Example Invocation and Output

```json
{
  "name": "get_customer_risk_profile",
  "arguments": {}
}
```

Success output: see the JSON object above.

---

## Tool-to-Agent Matrix

| Tool | Support agent (`SUPPORT_TOOLS`) | Risk agent (`RISK_TOOLS`) | Manager agent | Underlying layer |
|---|---|---|---|---|
| `get_order_details` | Allowed | Not allowed | Called directly in Python by `run_manager_agent` | SQLite ORM (`Order`) |
| `get_refund_history` | Allowed | Not allowed | Called directly in Python by `run_manager_agent` | SQLite ORM (`RefoundRequest`) |
| `check_delivery_status` | Allowed | Not allowed | Not called | SQLite ORM (`Tracking`) |
| `search_knowledge_base` | Allowed | Not allowed | Not called | ChromaDB (`support.rag`) |
| `escalate_to_manager` | Allowed with validation | Not allowed | — | Validation + `run_manager_agent` + `run_risk_agent` |
| `get_customer_risk_profile` | Not allowed | Allowed | Not called directly; risk report is inserted into manager prompt | SQLite ORM (`Order`, `RefoundRequest`) |

The manager agent itself has no LLM tool loop; it is given the results of the two direct Python lookups and the risk report as prompt context and must return a textual decision.

## Tool Serialization and Logging Notes

- Tool results are serialized with `json.dumps(..., ensure_ascii=False, default=str)` for message content and `AgentLog` payloads. `Decimal` fields are already converted to `str` in `get_order_details`; `datetime` values are formatted into strings in the tools; `default=str` is a fallback for any non-serializable values.
- `AgentLog` events:
  - Support agent: `tool_call_started` with `AgentLogEventType.TOOL_CALL`; `tool_execution_exception` and `tool_call_completed` with `AgentLogEventType.TOOL_RESULT`.
  - Risk agent: `risk_tool_call_started` with `AgentLogEventType.TOOL_CALL`; `risk_tool_execution_exception` and `risk_tool_call_completed` with `AgentLogEventType.TOOL_RESULT`.
  - Manager agent direct lookups: `manager_tool_call_started` with `AgentLogEventType.TOOL_CALL` (agent `"Manager"`, tool name and arguments), `manager_tool_call_completed` with `AgentLogEventType.TOOL_RESULT`, and `manager_internal_data_loaded` with `AgentLogEventType.MANAGER` containing the combined order/refund payloads.
- There is no separate tool registry module or management command; schemas, allowed sets, and dispatch branches must be kept in sync manually if a tool is added.
