# AI Agent

ShadRAG's AI layer lives in `support/agents.py`, with domain tool functions in `support/tools.py` and vector knowledge retrieval in `support/rag.py`. The application implements three cooperating agents, all using the same local Ollama model constant:

```python
MODEL_NAME = "gemma4:e2b"
MAX_SUPPORT_TOOL_ROUNDS = 8
MAX_RISK_TOOL_ROUNDS = 4
```

| Agent | Entry point | Role | Tools | Model call |
|---|---|---|---|---|
| Mira (customer support) | `run_support_agent(user, order, conversation)` | Customer-facing support for orders, refunds, tracking, policies; decides when to escalate | `SUPPORT_TOOLS` (5 tools) | `ollama.chat(..., tools=SUPPORT_TOOLS)` up to 8 rounds |
| Manager | `run_manager_agent(case_summary, user, order, conversation=None)` | Reviews case, order, refund history, risk report; returns textual refund/support decision | None (direct Python calls to `get_order_details` and `get_refund_history` before the model call) | `ollama.chat(...)` once, no tools |
| Risk Analyst | `run_risk_agent(user, case_summary, conversation=None)` | Advisory fraud/risk analysis using verified order/refund statistics | `RISK_TOOLS` (`get_customer_risk_profile` only) | `ollama.chat(..., tools=RISK_TOOLS)` up to 4 rounds |

The customer-facing agent is **Mira** in its system prompt, logs, and the conversation-detail template. Two inconsistencies exist in source comments/prompts: `support/agents.py` has the section comment `# SUPPORT AGENT - MAYA`, and the manager prompt labels the input `CASE SUMMARY PROVIDED BY MAYA` while referring to `Mira` elsewhere. Also, the knowledge-base section of `SUPPORT_SYSTEM_PROMPT` mentions "official CoolBreeze AC company documents", whereas the project, templates, and PDFs use the name ShadRAG. These are naming inconsistencies in prompts/comments, not separate implemented agents.

## How `agents.py`, `tools.py`, and `rag.py` Relate

```text
support/views.py (chat)
   └─ imports run_support_agent from support/agents.py
support/agents.py
   ├─ imports chat from ollama
   ├─ imports tools (support/tools.py)
   ├─ imports AgentLog, AgentLogEventType, Conversation (support/models.py)
   ├─ defines prompts, tool schemas, execute_tool, validation helpers, logging helpers, three agent runners
support/tools.py
   ├─ imports Order, RefoundRequest, Tracking, RefoundRequestStatusType (orders/models.py)
   ├─ imports search_knowledge_base from support/rag.py
   └─ implements get_order_details, get_refund_history, check_delivery_status, get_customer_risk_profile, rag_knowledge
support/rag.py
   ├─ imports pypdf PdfReader, chromadb, DefaultEmbeddingFunction
   ├─ initializes Chroma PersistentClient and collection at module import
   └─ implements chunk_text, load_documents, search_knowledge_base
```

Implications:

- Importing `support.agents` imports `support.tools`, which imports `support.rag`, which opens `./chromadb` immediately. ChromaDB initialization is a side effect of URL loading/startup.
- `agents.py` owns orchestration, prompts, validation, model calls, and logging; `tools.py` owns data access; `rag.py` owns vector storage/retrieval. There is no agent framework dependency beyond `ollama` and the Python standard library.

## Model Configuration and Ollama Integration

- **Runtime**: local Ollama via `from ollama import chat` in `support/agents.py`.
- **Model**: `MODEL_NAME = "gemma4:e2b"` for Mira, Manager, and Risk agents.
- **Call style**: synchronous, non-streaming `chat(model=MODEL_NAME, messages=..., tools=...)`. No `temperature`, `seed`, `num_ctx`, `keep_alive`, streaming callback, or timeout argument is passed. Manager agent omits `tools`; support and risk agents pass their respective `SUPPORT_TOOLS`/`RISK_TOOLS`.
- **Host configuration**: no host/port/URL is configured in ShadRAG code and no `OLLAMA_HOST` or other environment variable is read for Ollama. The `ollama` Python package's default local connection behavior applies.
- **Response handling**: the code reads `response.message.tool_calls` and `response.message.content`. Tool calls are read from `tool_call.function.name` and `tool_call.function.arguments or {}`.

## Conversation Management and Message History

### Request/view lifecycle

`support.views.chat(request, order_id)` (POST JSON):

1. Parses `json.loads(request.body)` and gets `message = data.get("message")`.
2. If message is missing/falsy, returns HTTP 400 `{"error": "empty message"}`.
3. Resolves `order = get_object_or_404(Order, id=order_id, user=request.user)`.
4. `conversation, created = Conversation.objects.get_or_create(user=user, order=order)`.
5. Saves the incoming user message:
   ```python
   Message.objects.create(
       conversation=conversation,
       role=MessageRoleType.USER,
       content=user_message,
   )
   ```
6. Calls `reply = run_support_agent(user, order, conversation)`.
7. Saves the returned reply:
   ```python
   Message.objects.create(
       conversation=conversation,
       role=MessageRoleType.ASSISTANT,
       content=reply,
   )
   ```
8. Returns `JsonResponse({"reply": reply})`.

`chat` has no `@login_required` or `@require_POST`; Django's CSRF middleware still applies to POST requests from the browser form/fetch flow. There is no registration/streaming path. The chat request remains open until the whole agent/tool/model loop finishes. If `run_support_agent` raises an unexpected exception, `views.chat` has no try/except: the user `Message` has already been persisted, no assistant message is saved for that failure, and Django returns a server error.

### History loaded by Mira

At the start of `run_support_agent`:

```python
conversation = Conversation.objects.get(id=conversation.id)

conversation_messages = []

for msg in conversation.messages.order_by("created_at"):
    conversation_messages.append({
        "role": msg.role,
        "content": msg.content,
    })
```

- All persisted messages for the conversation are loaded in ascending `created_at` order. There is no token/character limit, no truncation, no summarization, and no sliding window.
- The current user message is already saved by `views.chat`, so it is included in this list.
- Persisted roles are only `user` and `assistant` (`MessageRoleType`). Tool calls, assistant tool-call messages, and tool result payloads are **not** saved as `Message` rows. They are appended only to the in-memory `conversation_messages` list for the duration of the current request. On a later user message, the model sees prior user/assistant text only, not prior tool transcripts (though staff can inspect tool activity in `AgentLog`).
- The static list of persisted messages is converted to dictionaries; the assistant tool-call message appended during a loop is the Ollama `Message` object returned by `response.message` (mixed with plain dicts in the same list).
- There is no unique constraint on `(Conversation.user, Conversation.order)`; normal flow relies on `get_or_create`, and `orders.views.orders_detail` uses `Conversation.objects.get(...)` catching only `DoesNotExist`. Duplicate conversations can cause lookup errors.

### Logging and audit trail

`AgentLog` rows are written by helper functions:

- `log_agent_event(conversation, event_type, message)`: if `conversation is None`, logs a warning and returns `None`; non-string messages are serialized with `json.dumps(..., ensure_ascii=False, default=str)`; `AgentLog.objects.create(...)` is wrapped in try/except so logging failure does not interrupt the support workflow.
- `log_json_event(conversation, event_type, title, payload=None)`: stores `{"event": title}` plus optional `"data": payload`.
- `get_tool_call_data(tool_call)`: converts tool calls into `{"name": ..., "arguments": ...}` or `{"tool_call": str(tool_call)}`.

Event types stored (`AgentLogEventType`): `support`, `tool_call`, `tool_result`, `manager`, `risk`, `final`. The code logs full system prompts, message histories, model responses, tool arguments/results, manager/risk payloads, and final replies. These records can contain conversation content and should be treated as staff-only data.

## System Prompt Architecture

All three prompts are large multi-line constants in `support/agents.py`: `SUPPORT_SYSTEM_PROMPT`, `MANAGER_SYSTEM_PROMPT`, `RISK_SYSTEM_PROMPT`. Runtime system messages are assembled by combining the constant with dynamic authenticated-customer and current-order context.

### `SUPPORT_SYSTEM_PROMPT` (Mira)

Identity and responsibilities:

- "You are Mira, an AI customer support agent at ShadRAG."
- Always use tools to gather facts; check order details, refund history, delivery status; resolve issues within authority; escalate when managerial assistance is required.

Refund workflow (declared mandatory in the prompt):

1. When a customer requests a refund, retrieve order details and refund history.
2. Check customer messages for a specific refund reason; generic phrases like "I want a refund", "Give me my money back", "I want my money", "Refund my order" do not count.
3. If no specific reason: ask why; do not call `escalate_to_manager`, do not request risk assessment, do not make a refund decision, wait for next message.
4. After a specific reason: include actual reason in case summary, call `escalate_to_manager`, wait for manager response, follow instructions.

Exception and escalation rules:

- Explicit request for a manager/supervisor/human support is an exception allowing escalation without waiting for a refund reason.
- Escalate when customer explicitly requests a manager, a refund reason is collected and a decision is needed, issue is outside authority, case is complicated/disputed/unusual, or customer remains dissatisfied.
- Include customer ID, order details, refund history, delivery info when relevant, complaint, stated refund reason, troubleshooting attempts, and why escalation is needed. Never invent a manager decision or claim a human manager was contacted.
- Never independently approve/deny a refund; refund decisions belong to the manager; never promise a refund before manager decision; denied refunds/missing info are not proof of fraud.

Knowledge base rules:

- Must call `search_knowledge_base` for refund policies/eligibility, warranty coverage/duration, warranty claims, covered/excluded items, compressor warranty, PCB/electronic component warranty, refrigerant leakage coverage, product specs/features, usage questions, or other company policy/product documentation.
- States the knowledge base contains official "CoolBreeze AC company documents" including Refund Policy, Warranty Policy, Product FAQs, and product documentation (brand-name inconsistency with ShadRAG).
- Search before answering documentation questions, write specific queries, use retrieved documents as source of truth, do not invent coverage/conditions, do not dump entire document, explain missing information honestly, and say when no relevant information is found.
- Knowledge base explains policies but does not authorize Mira to approve/deny refunds. Never guarantee a specific warranty claim approval unless an authorized manager made that decision.

Information-gathering and answer style:

- Internal information (order history, previous refund requests/decisions/reasons for denial, payment records, delivery records, internal support records) should come from tools; never ask customers for internal company information or to explain previous refund decisions; never invent missing info.
- Customer information (current refund reason, product problem description, details unavailable in company records) can be asked from the customer.
- Personality: friendly, professional, patient, clear, concise, empathetic, no emojis.
- Customer-facing response rules: plain text only, no Markdown, no bold, no bullet points, maximum 3-4 sentences, one clear question at a time.

Dynamic support system message appended in `run_support_agent`:

```python
system_message = {
    "role": "system",
    "content": f"""
    {SUPPORT_SYSTEM_PROMPT}

    AUTHENTICATED CUSTOMER:

    Customer ID: {user.id}

    CURRENT ORDER:

    Order ID: {order.id}
    Product: {order.product_name}
    Status: {order.get_status_display()}
    Amount: {order.amount}
    Tracking Number: {order.tracking_number or "Not available"}

    IMPORTANT APPLICATION RULES:
    ...
    """
}
```

The dynamic rules tell Mira to use only the authenticated customer ID, never another customer's ID, use `get_order_details` for order info, `get_refund_history` for refund requests, `check_delivery_status` for tracking, ask for an initial refund reason, not escalate without a specific reason unless a manager is explicitly requested, note that the application independently validates refund reasons, use only `SUPPORT_TOOLS`, never invent tool names/parameters, and never make final refund/warranty claim approval decisions.

### `MANAGER_SYSTEM_PROMPT`

- Identity: senior customer support manager at ShadRAG; Mira has escalated a customer case.
- Responsibilities: review complete case summary, verified order info, refund history, previous decisions, risk analyst report; make refund decisions when sufficient evidence exists; give Mira clear actionable instructions.
- Decision options: `APPROVE_REFUND`, `DENY_REFUND`, `REQUEST_CUSTOMER_INFORMATION`, `REQUEST_INTERNAL_INVESTIGATION`, `PROVIDE_SUPPORT_INSTRUCTIONS`.
- Rules: base decisions on verified facts; never invent/assume missing information; explain reasoning; give a specific Mira action; risk assessment is advisory; MEDIUM/HIGH risk does not automatically justify denial; previous denied refund requests alone do not justify denial; consider order status and actual complaint; do not decide without sufficient evidence; do not confuse an approved request with a completed refund.
- Information-gathering rules distinguish internal records from customer information; never ask customer for internal records; instruct Mira to retrieve missing internal info; report unavailable info explicitly.
- Output format expected: `Decision: [ONE DECISION OPTION]`, `Case Assessment:`, `Reason:`, `Instructions for Mira:`, `Customer Message Guidance:`.

The runtime user message sent to the manager model contains: authenticated customer ID, serialized `order_details` from direct tool call, serialized `refund_history`, `CASE SUMMARY PROVIDED BY MAYA:` + `case_summary`, `RISK ANALYST REPORT:` + `risk_assessment`, and reminders not to request internal info, to use supplied DB records as source of truth, not assume missing info indicates fraud, not auto-deny from risk score, and specify customer questions or unavailable internal info. The label "MAYA" conflicts with the agent name "Mira" used elsewhere.

### `RISK_SYSTEM_PROMPT`

- Identity: senior Fraud Risk Analyst at ShadRAG; evaluates customer risk using verified order and refund information; does not communicate with customers or make final refund decisions; report goes only to support manager.
- Risk levels: `LOW`, `MEDIUM`, `HIGH`, `INSUFFICIENT DATA` with definitions in the prompt.
- Fairness/evidence rules: base every assessment on evidence; never invent history/transactions/statistics; never classify fraud from a single request or high refund count alone; denied requests are not evidence of fraud and multiple denials alone must not increase risk; distinguish requested/approved/denied/cancelled/successfully processed refunds; ratio is descriptive not independent fraud evidence; missing information is not suspicious; initial refund request without explanation is normal; don't use customer emotions/language as risk indicators; never recommend denial solely because of risk level; don't make final decision.
- Tool rule: MUST call `get_customer_risk_profile` before assessment; use database info as primary source; never alter returned numbers; if tool fails, report profile could not be retrieved.
- Output format: Risk Level, Customer Risk Profile, Verified Facts, Risk Signals, Positive Signals, Missing Information, Risk Assessment, Recommendation, Final Note ("This assessment is advisory, not a final refund decision.").

Dynamic risk system message adds authenticated customer ID and rules (must call tool, app supplies customer ID, never request/use another ID, no invented data, missing info not suspicious, denied requests not completed refunds, analyst not final decision-maker, never approve/reject, only `RISK_TOOLS`). The risk agent's initial user message contains the case summary and asks for analysis of the authenticated customer's risk profile using verified DB data.

## Tool Calling Mechanism

### Support agent loop

`run_support_agent` runs `for round_number in range(1, MAX_SUPPORT_TOOL_ROUNDS + 1)`. Each round:

1. Logs `support_model_request` with round, model, and `[system_message, *conversation_messages]`.
2. Calls `chat(model=MODEL_NAME, messages=[system_message, *conversation_messages], tools=SUPPORT_TOOLS)`.
3. On exception: logs `support_model_error`, logs exception, logs final fallback, returns:
   `"I'm sorry, but I couldn't process your request right now. Please try again shortly."`
4. Logs `support_model_response` with content and tool call data.
5. If no tool calls: chooses `assistant_message.content` or fallback `"I'm sorry, but I couldn't generate a response. Could you please try again?"`; logs `AgentLogEventType.FINAL` and `support_agent_completed`; returns the text.
6. Appends `assistant_message` to `conversation_messages`.
7. For each tool call:
   - Reads `tool_name = tool_call.function.name`, `tool_input = tool_call.function.arguments or {}`.
   - Logs `tool_call_started` (`TOOL_CALL`, agent `"Mira"`).
   - If not in `allowed_tools` (the five support tool names), sets `result = {"success": False, "error": f"Unknown tool: {tool_name}"}` without execution.
   - Else calls `execute_tool(tool_name=..., tool_input=..., user=user, order=order, conversation_messages=conversation_messages, conversation=conversation)` inside try/except; exceptions become `{"success": False, "error": str(error)}` and log `tool_execution_exception`.
   - Logs `tool_call_completed` (`TOOL_RESULT`) and appends tool result via `append_tool_result(conversation_messages, tool_name, result)`.
8. After the loop exhausts 8 rounds without a non-tool-call answer: logs `support_agent_max_rounds_reached` (`max_rounds=8`) and `FINAL`, returns:
   `"I'm sorry, but I couldn't complete your request right now. Please try again shortly."`

Tool result message format:

```python
def append_tool_result(messages, tool_name, result):
    messages.append({
        "role": "tool",
        "tool_name": tool_name,
        "content": serialize_tool_result(result),
    })
```

### Risk agent loop

`run_risk_agent` is analogous with `MAX_RISK_TOOL_ROUNDS = 4` and `allowed_tools = {"get_customer_risk_profile"}`:

- Logs `risk_model_request`, `risk_model_response`, `risk_tool_call_started`, `risk_tool_execution_exception`, `risk_tool_call_completed`, `risk_agent_completed`, `risk_agent_max_rounds_reached`; final reports saved with `AgentLogEventType.RISK`.
- On model exception: logs `risk_model_error`, logs exception, saves and returns:
  `"Risk Level: INSUFFICIENT DATA\nThe risk profile could not be retrieved or analyzed."`
- On empty content with no tool calls: fallback
  `"Risk Level: INSUFFICIENT DATA\nThe risk assessment could not be completed."`
- Tool calls are validated against `{"get_customer_risk_profile"}`; disallowed tools get `{"success": False, "error": "Unknown tool: ..."}` and are not executed. `execute_tool` is called with `user=user` and `conversation=conversation` only (no `order`, `conversation_messages`).
- After 4 rounds without final text: saves and returns
  `"Risk Level: INSUFFICIENT DATA\nThe risk assessment reached its execution limit."`

### Manager agent execution

`run_manager_agent(case_summary, user, order, conversation=None)`:

1. Logs `manager_agent_started` with customer ID, order ID, case summary.
2. Directly calls `tools.get_order_details(order_id=order.id, user_id=user.id)` and logs `manager_tool_call_started` / `manager_tool_call_completed` (`TOOL_CALL`/`TOOL_RESULT` event types, agent `"Manager"`).
3. Directly calls `tools.get_refund_history(user_id=user.id)` and logs likewise.
4. Logs `manager_internal_data_loaded` (`MANAGER`) with both payloads.
5. Calls `run_risk_agent(user=user, case_summary=case_summary, conversation=conversation)`.
6. Builds `manager_messages` (system prompt + user message with data) and logs `manager_model_request`.
7. Calls `chat(model=MODEL_NAME, messages=manager_messages)` without `tools`.
8. Uses `response.message.content` or fallback:
   `"Decision: REQUEST_INTERNAL_INVESTIGATION\n\nThe manager could not generate a decision. Please arrange further review."`
9. Logs the decision with `AgentLogEventType.MANAGER`, logs `manager_agent_completed` with `{"decision_report": manager_result}`, returns the raw text string.
10. Any exception logs `manager_agent_error`, logs exception, and re-raises.

Because the manager decision is raw text, ShadRAG does not parse or enforce the decision enum programmatically, does not update `RefoundRequest.status`, and does not send the manager's report directly to the customer; it returns to Mira as the tool result of `escalate_to_manager`.

### Escalation validation helpers

- `normalize_text(value)`: `str(value or "").lower().strip()`, then `re.sub(r"\s+", " ", value)`.
- `is_explicit_manager_request(messages)`: checks each message with `message.get("role") == "user"`; normalizes content; returns `True` if any regex/substring pattern matches: `\bmanager\b`, `\bsupervisor\b`, `\bhuman support\b`, `\bhuman agent\b`, `\breal person\b`, `\bspeak to a person\b`, `\btalk to a person\b`, `\bspeak with someone\b`, `\btalk to someone\b`, `\bmanager please\b`, `\bcall your manager\b`, `مدیر`, `سرپرست`, `اپراتور انسانی`, `پشتیبان انسانی`, `مسئول پشتیبانی`. It scans the entire `conversation_messages` list, including older turns, so an earlier request for a manager can satisfy later escalation checks in the same request loop/history.
- `get_customer_messages(messages)`: normalized contents of messages with `role == "user"` and truthy content.
- `has_customer_provided_refund_reason(messages, claimed_reason)`:
  - False if `claimed_reason` falsy; normalized length `< 5` → False.
  - False if normalized reason contains any generic item (exact list in source: `i want a refund`, `i wanna refund`, `i want my money back`, `i wanna get refund`, `give me my money`, `get my money`, `refund my money`, `i need a refund`, `i want to return it`, `give me refund`, `refund please`, `پولم رو پس بده`, `پولم را پس بده`, `میخوام پولم رو پس بگیرم`, `می خواهم پولم را پس بگیرم`, `درخواست بازپرداخت دارم`) via substring test.
  - True only if normalized claimed reason is a substring of at least one normalized customer message.

`execute_tool` requires `order is not None` and `conversation_messages is not None` for `escalate_to_manager`; otherwise raises `ValueError`. If validation fails, returns:

```json
{
  "success": false,
  "escalation_blocked": true,
  "reason": "CUSTOMER_REFUND_REASON_REQUIRED",
  "message": "Manager escalation was blocked because the customer has not provided a specific refund reason. Ask the customer why they want a refund. Do not call the manager again until the customer provides a specific reason."
}
```

`customer_reason` is validated but only `case_summary` is passed to `run_manager_agent`.

**Runtime verification caveat**: `conversation_messages` contains plain dictionaries plus the Ollama `Message` object appended for assistant tool calls. The validation helpers call `.get("role")` on each entry. Whether Ollama's `Message` object supports `.get` was not verified in this inspection environment (the `ollama` package is not installed here); if it does not, escalation validation could raise an exception when processing a mixed message list, which the support loop would catch as a tool error. This is an unverified integration point to test with the actual installed `ollama` version.

## RAG Integration in the Agent

Mira sees the knowledge base only through the `search_knowledge_base` tool:

1. Prompt instructs Mira to call `search_knowledge_base` for policy/warranty/refund eligibility/product FAQ questions before answering.
2. `execute_tool` dispatches to `tools.rag_knowledge(tool_input["query"])` → `{"result": search_knowledge_base(query)}` in `support/rag.py`.
3. `search_knowledge_base` queries ChromaDB collection `shadrag` with `n_results=3` and returns top chunks joined by `"\n\n"` or `"No relevant information found in company documents."`.
4. The tool result is serialized and appended as a `role: "tool"` message; Mira's next Ollama round receives it as context and composes the final answer.

The retrieved chunks do not carry citations or source metadata; Mira cannot determine which PDF/page a chunk came from from the tool output alone (chunk IDs/source files are not returned). The current `warranty_policy.pdf` contains refund-policy text instead of warranty coverage rules; the model is instructed to rely on retrieved documents and state when information is unavailable, so warranty-specific questions may receive missing/refund-policy-based responses unless the file is corrected and reingested. See [RAG](rag.md).

## Context Management Summary

- **System context**: static prompt + authenticated `user.id` + current order fields (for Mira); static prompt + customer ID + rules (for risk); static prompt + data/case/risk report (for manager).
- **Conversation context**: all persisted `Message` rows for the conversation, unbounded; tool transcripts exist only during the current request.
- **Tool context**: each tool result is JSON-serialized into a tool-role message in the local model message list; support/risk loops keep a maximum of 8/4 rounds.
- **Cross-request persistence**: only user/assistant `Message` rows and `AgentLog` rows persist; no agent memory/state store, vector memory, or summarization exists.
- **Security scoping**: tools filter by `user.id` supplied by the server; allowed-tool sets reject tool names outside the schema for each agent. There is no separate prompt-injection sanitizer or output content filter in code; prompts contain behavioral rules only.

## User Message to AI Response Sequence

```mermaid
sequenceDiagram
    autonumber
    participant U as User browser
    participant V as support.views.chat
    participant DB as SQLite Django ORM
    participant A as run_support_agent
    participant O as Ollama gemma4:e2b
    participant EX as execute_tool
    participant T as support.tools
    participant R as support.rag
    participant C as ChromaDB shadrag

    U->>V: POST /support/chat/order_id/ message + CSRF
    V->>DB: get Object Order id=order_id user=request.user
    V->>DB: get_or_create Conversation user and order
    V->>DB: create Message role=user
    V->>A: run_support_agent user order conversation
    A->>DB: load Conversation messages ordered created_at
    A->>DB: AgentLog SUPPORT support_agent_started and context
    loop rounds 1 to 8
        A->>O: chat model gemma4:e2b messages + SUPPORT_TOOLS
        O-->>A: message content + tool_calls
        alt no tool calls
            A->>DB: AgentLog FINAL and support_agent_completed
            A-->>V: final reply string
        else tool calls
            A->>A: append assistant Message to local messages
            loop each tool call
                A->>A: check allowed_tools
                A->>EX: execute_tool tool name input user order messages conversation
                alt search_knowledge_base
                    EX->>R: rag_knowledge query
                    R->>C: collection.query n_results=3
                    C-->>R: documents
                    R-->>EX: result text
                else escalate_to_manager allowed
                    EX->>EX: validate manager request or refund reason
                    Note over EX: Manager and Risk agents run nested Ollama loops
                    EX-->>EX: manager report string
                else data tools
                    EX->>T: order/refund/delivery/risk function with user_id
                    T->>DB: ORM query
                    DB-->>T: rows
                    T-->>EX: result dict
                end
                EX-->>A: result or error dict
                A->>DB: AgentLog TOOL_CALL and TOOL_RESULT
                A->>A: append role=tool serialized result
            end
        end
    end
    A-->>V: max rounds fallback text
    V->>DB: create Message role=assistant content=reply
    V-->>U: HTTP 200 JSON reply
```

## Manager and Risk Escalation Sequence

```mermaid
sequenceDiagram
    autonumber
    participant M as Mira run_support_agent
    participant EX as execute_tool
    participant MA as run_manager_agent
    participant DB as SQLite ORM
    participant RA as run_risk_agent
    participant O as Ollama gemma4:e2b
    participant L as AgentLog

    M->>EX: execute_tool escalate_to_manager case_summary customer_reason
    EX->>EX: validate explicit manager request or refund reason
    alt validation failed
        EX-->>M: escalation_blocked CUSTOMER_REFUND_REASON_REQUIRED
    else validation passed
        EX->>MA: run_manager_agent case_summary user order conversation
        MA->>L: AgentLog MANAGER manager_agent_started
        MA->>DB: tools.get_order_details order.id user.id
        MA->>L: AgentLog TOOL_CALL and TOOL_RESULT
        MA->>DB: tools.get_refund_history user.id
        MA->>L: AgentLog TOOL_CALL and TOOL_RESULT and manager_internal_data_loaded
        MA->>RA: run_risk_agent user case_summary conversation
        loop rounds 1 to 4
            RA->>O: chat with RISK_TOOLS
            O-->>RA: tool_call get_customer_risk_profile or text
            RA->>DB: get_customer_risk_profile user.id
            RA->>L: AgentLog RISK and TOOL_CALL and TOOL_RESULT
        end
        RA-->>MA: risk report text
        MA->>O: chat MANAGER_SYSTEM_PROMPT + order refund risk case summary
        O-->>MA: manager decision report text
        MA->>L: AgentLog MANAGER decision and completed
        MA-->>EX: manager report string
        EX-->>M: manager report as tool result
        M->>M: append tool result and continue support loop
    end
```

## Failure Scenarios

| Scenario | Actual behavior in code |
|---|---|
| Ollama service down/connection error/model missing during Mira's call | Caught inside round; logs `support_model_error` and exception; logs and returns fixed apology text `"I'm sorry, but I couldn't process your request right now. Please try again shortly."`; `views.chat` saves this as assistant `Message` and returns 200 JSON. |
| Mira returns no content and no tool calls | Returns fixed fallback `"I'm sorry, but I couldn't generate a response. Could you please try again?"`; logged as `FINAL`. |
| Mira exceeds 8 tool rounds | Logs `support_agent_max_rounds_reached`; returns `"I'm sorry, but I couldn't complete your request right now. Please try again shortly."`; saved as assistant message. |
| Model returns a tool name not in agent's allowed set | No execution; `{"success": False, "error": "Unknown tool: <name>"}` is logged and appended as tool result; model gets another round. |
| Tool raises exception (missing key, invalid value, DB error, Chroma error, manager failure) | Caught in support/risk tool loop; result becomes `{"success": False, "error": str(error)}`; exception logged (`tool_execution_exception` / `risk_tool_execution_exception`); loop continues. |
| Escalation validation fails | Returns blocked dictionary with `escalation_blocked: True` and reason code; no manager agent runs. |
| Risk model error | Risk agent catches, logs `risk_model_error`, saves/returns `"Risk Level: INSUFFICIENT DATA\nThe risk profile could not be retrieved or analyzed."`; manager continues with that report. |
| Risk agent returns no content/no tool calls | Fallback `"Risk Level: INSUFFICIENT DATA\nThe risk assessment could not be completed."` saved as `RISK` log and returned to manager. |
| Risk agent exceeds 4 rounds | Returns `"Risk Level: INSUFFICIENT DATA\nThe risk assessment reached its execution limit."` saved as `RISK` log. |
| Manager model error or exception in manager flow | Logs `manager_agent_error`, re-raises; Mira's support loop catches it as tool execution exception and sends an error tool result back to Mira; Mira can reply to customer. |
| Manager returns empty content | Manager fallback `"Decision: REQUEST_INTERNAL_INVESTIGATION\n\nThe manager could not generate a decision. Please arrange further review."`; logged and returned to Mira. |
| Logging write failure | `log_agent_event` catches exception, logs to Python logger, returns `None`; support flow is not interrupted. |
| `support.rag` import/ChromaDB initialization failure | Exception propagates during import of `support.rag` → `support.tools` → `support.agents` → `support.views` → URLconf; Django URL loading/server startup fails rather than handling per-chat. See [Troubleshooting](troubleshooting.md). |
| `views.chat` unexpected exception outside loop (e.g., DB failure saving message, duplicate Conversation lookup) | No try/except in view; user message may already be saved; request returns server error and no assistant message is saved for that failed call. |
| Anonymous or GET request to `/support/chat/<id>/` | No login/POST decorator: anonymous order lookup with `AnonymousUser` errors; GET returns `None` from view (Django raises error for missing HttpResponse). Not intended public API behavior. |
| Ollama `Message` object in `conversation_messages` used by `.get("role")` in escalation validation | Unverified at runtime in this environment; potential AttributeError depending on ollama library implementation (see caveat above). |

## Related Documents

- [Tools](tools.md) for exact tool schemas/results/errors.
- [RAG](rag.md) for ChromaDB/knowledge-base behavior.
- [Architecture](architecture.md) for request/response diagrams.
- [Database](database.md) for `Conversation`, `Message`, `AgentLog` persistence.
