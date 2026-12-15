# Frontend

ShadRAG's frontend consists of server-rendered Django HTML templates with inline CSS and vanilla JavaScript. There is no Node.js build, single-page framework, static CSS/JS directory, or API client library. The seven templates live under the top-level `templates/` directory, which `core/settings.py` configures via `TEMPLATES[0]["DIRS"] = ['templates']`.

## Template Architecture

| Template | Type | Purpose |
|---|---|---|
| `templates/accounts/login.html` | Standalone page | Login form rendered by Django `LoginView`. |
| `templates/home/index.html` | Standalone page | Public landing page for ShadRAG. |
| `templates/orders/order_list.html` | Standalone page | Authenticated customer order list. |
| `templates/orders/order_detail.html` | Standalone page | Order details, refunds, and embedded support chat with JavaScript `fetch`. |
| `templates/support/dashboard_base.html` | Base template | Staff dashboard shell with blocks `title`, `page_title`, `extra_css`, `content`, `extra_js`; sidebar/topbar/logout form. |
| `templates/support/dashboard.html` | Extends `support/dashboard_base.html` | Staff conversation list. |
| `templates/support/conversation_detail.html` | Extends `support/dashboard_base.html` | Staff conversation transcript + agent activity log viewer; includes incomplete SSE client. |

Common template characteristics verified in source:

- Each customer/public page is a self-contained HTML document (`<!DOCTYPE html>`) with all CSS in a `<style>` block and JavaScript in `<script>` blocks. Only the two staff pages use template inheritance through `dashboard_base.html`.
- The templates link to Google Fonts (`Inter`) and Google Material Symbols Rounded via external `<link>` tags; there are no local font files or static assets in the repository. Offline styling still uses fallback fonts/material text but external icon/font loading depends on network access.
- Styling uses CSS custom properties such as `--primary: #5355c9`, `--background: #f8f7fc`, `--surface`, and status badge classes. `order_list.html` and `order_detail.html` display amounts with the Indian Rupee symbol `₹` before `{{ order.amount }}` even though fixtures are generic decimal values.
- `templates/home/index.html` contains `{% load static %}` but does not reference any static file; `STATIC_URL = 'static/'` is configured in settings but no static files directory exists.
- Django autoescaping is active for template variables. In `order_detail.html`, dynamic chat text is inserted with `element.textContent = text`, avoiding HTML interpretation of model replies.

### Screenshot placeholders

Actual screenshots are not present in the repository; no screenshots are included. Use these clearly labeled placeholders for future documentation assets:

> **Screenshot placeholder — Login page (`/login/`):** add a capture of the ShadRAG login card here when available.

> **Screenshot placeholder — Home page (`/`):** add a capture of the public landing page and cards here when available.

> **Screenshot placeholder — Orders list (`/orders/`):** add a capture of the customer order list here when available.

> **Screenshot placeholder — Order detail and chat (`/orders/<order_id>/`):** add a capture of order details with the support chat open here when available.

> **Screenshot placeholder — Staff conversation detail (`/support/dashboard/<conversation_id>/`):** add a capture of the transcript and activity panel here when available.

## Available Pages and Navigation

The implemented user journey differs slightly from a generic Login → Home → Orders flow because `/` is a public landing page and `/login/` is a dedicated page:

```text
Public visitor
  /  (home/index.html)
   ├─ Sign In -> /login/ -> successful POST -> /orders/ (LOGIN_REDIRECT_URL)
   ├─ Orders card -> /orders/ -> login_required redirects to /login/?next=/orders/
   ├─ Support Dashboard card -> /support/dashboard/ -> staff_member_required
   └─ Admin link/route -> /admin/ (Django admin)

Authenticated customer
  /orders/ -> /orders/<order_id>/ -> "Get Support" chat panel -> POST /support/chat/<order_id>/ -> reply appended

Staff/superuser
  /login/ or /admin/login/ -> /support/dashboard/ -> /support/dashboard/<conversation_id>/
```

### Login page (`/login/` → `templates/accounts/login.html`)

- Rendered by `auth_views.LoginView(template_name="accounts/login.html")`; route name `login`.
- Form: `method="POST"`, `{% csrf_token %}`, hidden input `name="next"` with `value="{{ next|default:'' }}"`, username field (`id="username"`, `name="username"`), password field (`id="password"`, `name="password"`, `autocomplete="current-password"`), submit button.
- Displays a generic error box when `form.errors` is truthy ("Invalid username or password. Please try again.") and a `next` notice block if a `next` value exists.
- Vanilla JS password-visibility toggle button (`id="passwordToggle"`) switches input type between `password` and `text` and updates icon/label.
- Link back to home: `{% url 'index' %}`.
- No registration, "forgot password", or demo credential hints exist.
- On success without `next`, Django redirects to `LOGIN_REDIRECT_URL = "/orders/"`; with `next`, Django follows the validated next URL.

### Home page (`/` → `templates/home/index.html`)

- Served by `core.urls` via `TemplateView.as_view(template_name="home/index.html")`, URL name `index`; public (no login required).
- Header brand links to `{% url 'index' %}`; shows a user chip with `Welcome back, {{ user.first_name|default:user.username }}` when `user.is_authenticated`, otherwise Sign In link to `{% url 'login' %}`.
- Hero action: Sign In link for anonymous users or `Open Support Dashboard` link to `{% url 'dashboard' %}` when authenticated.
- App cards:
  - Order Management card → `{% url 'orders_list' %}` (`/orders/`).
  - Customer Support card → `{% url 'dashboard' %}` (`/support/dashboard/`, staff-only).
- Footer year rendered via JavaScript `new Date()`; version label v1.0.0 in template text.
- Theme button toggles `document.body.classList.toggle("dark-mode")` and swaps its icon text; however the template defines no `.dark-mode` CSS rules, so the toggle does not change visible colors. There is no `prefers-color-scheme` handling in source.
- No JavaScript data fetching; all navigation is ordinary HTML links.

### Orders list (`/orders/` → `templates/orders/order_list.html`)

- View `orders.views.orders_list`, `@login_required`; route `orders_list`.
- Header brand, logout form (`method="POST"`, `action="{% url 'logout' %}", {% csrf_token %}`), home link.
- Summary shows `{{ orders.count }}` and pluralized order count text.
- Iterates `{% for order in orders %}` and shows:
  - `order.product_name`, `order.id`, formatted `order.created_at` (`d M Y`),
  - `order.carrier` if set,
  - `₹{{ order.amount }}`,
  - CSS status badge `class="badge-{{ order.status }}"` with different label/icon branches for `pending`, `dispatched`, `delivered`, `cancelled`,
  - link to detail: `{% url 'order_detail' order.id %}`.
- Empty state when no orders exist, with link to home.
- Footer year via JavaScript.

### Order detail and chat (`/orders/<order_id>/` → `templates/orders/order_detail.html`)

- View `orders.views.orders_detail`, `@login_required`; route name `order_detail`.
- Header: brand link, logout POST form, back link to `{% url 'orders_list' %}`.
- Page title `Order #{{ order.id }} — ShadRAG`; order card displays `order.id`, `order.product_name`, status badge from `order.status`, `₹{{ order.amount }}`, and formatted order creation date.
- Delivery card shown when `order.carrier`/`order.tracking_number`/`order.delivery` content exists (template conditionally renders delivery info).
- Refunds card when `{% if refunds %}`: iterates `refunds` (no explicit ordering in view) showing refund description, status badge/text, requested date (`refund.created_at`).
- Help card with "Get Support" button calling global `showChat()`; initial chat state is hidden (`chat-box`). `hideChat()` closes/returns to help card.
- Chat panel:
  - Displays all `previous_messages` rendered server-side: `msg.role == 'user'` → `.customer-message`; otherwise `.agent-message`. If no previous messages, shows a greeting bubble using the authenticated user's first name (or username) and mentions the order.
  - Message input `id="chat-input"` with placeholder "Type your message...", send button `id="send-btn"` calling `sendMessage()`, Enter key handler (Shift+Enter behavior not explicitly needed to detail).
  - JavaScript constants:
    ```javascript
    const CHAT_URL = "/support/chat/{{ order.id }}/";
    const csrfToken = "{{ csrf_token }}";
    ```
  - `sendMessage()`:
    1. Trims input, ignores empty text.
    2. Appends the customer bubble via `appendMessage(message, "customer")`, clears input, disables input/send button.
    3. Starts a `setTimeout` (~1 second) before showing animated `.typing-indicator` dots.
    4. Calls `fetch(CHAT_URL, { method: "POST", headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken }, body: JSON.stringify({ message: message }) })`.
    5. Parses JSON; on `response.ok` reads `data.reply` and appends assistant bubble via `appendMessage(data.reply, "assistant")`; on non-OK or exception appends an error bubble ("Sorry, something went wrong. Please try again.") as an assistant-style bubble and logs `console.error("Chat error:", error)`.
    6. Clears typing timeout, removes typing indicator, re-enables input/send button, scrolls messages to bottom.
  - `appendMessage(text, sender)` creates a bubble div with class `customer-message` when `sender === "customer"` and `agent-message` otherwise (including `"assistant"`), and sets `div.textContent = text` (comment in source: "Use textContent to prevent HTML injection").
  - Conversation creation is implicit: no conversation object is needed in the template when none exists; the first POST lets `support.views.chat` call `get_or_create`.
- One subtlety: `orders.views.orders_detail` uses `get_object_or_404(Order, id=order_id)` without checking ownership. The page itself renders whatever order ID is requested; chat POST is ownership-checked by `support.views.chat`. See [Orders](orders.md).

### Staff support dashboard (`/support/dashboard/` → `templates/support/dashboard.html`)

- View `support.views.dashboard`, `@staff_member_required`; route name `dashboard`.
- Extends `support/dashboard_base.html`; blocks used: `title` = "Conversations", `page_title` = "Conversations", `extra_css`, `content`, `extra_js`.
- Base layout (`dashboard_base.html`):
  - Sidebar brand link to `{% url 'index' %}`, single navigation link "Conversations" to `{% url 'dashboard' %}` with active-state block, user profile block (uses `request.user` name/username; staff badge), logout POST form (`action="{% url 'logout' %}"`, CSRF token).
  - Mobile sidebar toggle JS functions `toggleSidebar()`/`closeSidebar()` and overlay; responsive CSS breakpoint.
  - Topbar with mobile menu button and page title block; footer line and current year via JS.
- Dashboard content:
  - Total conversation count `{{ conversations.count }}` (template calls `.count` on the QuerySet).
  - Table of conversations passed by the view ordered by `-created_at`; per row: customer avatar/initial, customer name (name or username), order ID, product name, `Manager Involved` column using `conv.manager_involved` property, `Risk Assessed` column using `conv.risk_assessed` property, order status badge, created date, link to `{% url 'conversation_detail' conv.id %}`.
- No pagination, filters, search inputs, or live auto-refresh; the view passes all conversations (`Conversation.objects.all().order_by("-created_at")`). Template property calls generate queries per row (N+1 behavior).

### Staff conversation detail (`/support/dashboard/<conversation_id>/` → `templates/support/conversation_detail.html`)

- View `support.views.conversation_detail`, `@staff_member_required`; route name `conversation_detail`.
- Extends `dashboard_base.html`; blocks `title` = "Conversation #{{ conversation.id }}", `page_title` = "Conversation Details", `extra_css`, `content`, `extra_js`.
- Content layout:
  - Header with customer/order context and back link to `{% url 'dashboard' %}`; conversation metadata/status blocks.
  - Chat transcript panel: loops `messages` (view loads ordered by `created_at`), renders user messages on one side and assistant messages on the other with sender labels; empty state text if no messages.
  - Agent activity panel: loops `agentlogs` (ordered by `created_at`); uses `log.get_event_type_display` for badge text (`badge` class), timestamp, and stores raw `log.message` in `data-log-message="{{ log.message }}"` attribute. JavaScript parses JSON log messages and renders structured key/value trees with expand/collapse/raw-toggle controls; plain/fallback messages rendered as text. It also tracks message and activity counts.
- **Incomplete SSE integration**:
  - Script defines `conversationId = {{ conversation.id }}` and:
    ```javascript
    const streamURL = `/support/dashboard/stream/${conversationId}/`;
    const source = new EventSource(streamURL);
    ```
  - `source.onmessage` parses JSON and handles `event.type === "done"` (hides spinner), `"user_message"` (appends customer message, then shows spinner), `"final"` (renders activity log and appends assistant message labeled "Mira"), and other events by rendering an activity log entry and showing a spinner.
  - `source.onopen` sets status "Live"; `source.onerror` logs "SSE connection interrupted.", hides spinner, sets status `"Disconnected"`, and closes the source.
  - **No `/support/dashboard/stream/<conversation_id>/` route exists in `support/urls.py` or view in `support/views.py`.** The server returns 404 for the EventSource request; the client shows `Disconnected`. Initial server-rendered transcript/logs still appear, and there is no polling fallback or manual refresh button in code. This is a partially implemented frontend feature and should be treated as non-working live streaming.
- Access: `@staff_member_required` restricts the page to `is_staff=True` users (superusers included). It exposes full conversation transcripts and agent logs (including system prompts and tool payloads); treat as staff-only data.

## How Frontend Requests Reach Backend Views

| UI action | HTTP request | Backend | Result |
|---|---|---|---|
| Open `/` | GET `/` | `TemplateView("home/index.html")` | Public landing HTML |
| Submit login form | POST `/login/` | Django `LoginView` (`templates/accounts/login.html`) | Session cookie + redirect `/orders/` or `next`; errors re-render form |
| Click logout | POST `/logout/` | Django `LogoutView` | Session cleared, redirect `/login/` (`LOGOUT_REDIRECT_URL`) |
| Open orders | GET `/orders/` | `orders.views.orders_list` (`@login_required`) | HTML list of `request.user` orders |
| Open order | GET `/orders/<order_id>/` | `orders.views.orders_detail` (`@login_required`) | HTML order/refunds/previous messages + chat UI |
| Send chat message | POST `/support/chat/<order_id>/` (JSON body, `X-CSRFToken`) | `support.views.chat` | Creates messages/conversation, runs offline model/tool loop, returns `{"reply": "..."}` JSON or `400 {"error": "empty message"}` |
| Open staff dashboard | GET `/support/dashboard/` | `support.views.dashboard` (`@staff_member_required`) | Staff HTML conversation table |
| Open staff transcript | GET `/support/dashboard/<conversation_id>/` | `support.views.conversation_detail` (`@staff_member_required`) | Staff HTML transcript + logs |
| EventSource stream attempt | GET `/support/dashboard/stream/<conversation_id>/` | **No route implemented** | 404; SSE disconnected |

### CSRF and session behavior

- Django's `CsrfViewMiddleware` is enabled in `MIDDLEWARE`. Login/logout forms include `{% csrf_token %}`; the chat `fetch()` sends the token from `{{ csrf_token }}` in the `X-CSRFToken` header. The `chat` view is not `@csrf_exempt`, so browser requests must include a valid token (obtained by rendering the order detail page with a session).
- Authentication uses Django's session cookie (`sessionid`) and CSRF cookie (`csrftoken`); no token-based auth or CORS configuration exists.
- `support.views.chat` does not have `@login_required` or `@require_POST`; the UI only sends POST from a login-protected order page, but backend enforcement relies on the order ownership lookup and the missing decorators create error responses for anonymous/GET callers. See [Troubleshooting](troubleshooting.md).

## Related Documents

- [Architecture](architecture.md) — end-to-end diagrams.
- [Orders](orders.md) — views, access-control notes, admin.
- [AI Agent](ai-agent.md) — what happens behind the chat POST.
- [Troubleshooting](troubleshooting.md) — chat/CSRF/SSE issues.
