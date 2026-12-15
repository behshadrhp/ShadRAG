# ابزارها

ShadRAG توابع پایتونی ابزار را از طریق سازوکار tool-calling کتابخانهٔ `ollama` در اختیار عامل‌های مدل زبانی می‌گذارد. طرح‌وارهٔ ابزارها در `support/agents.py` (`SUPPORT_TOOLS` و `RISK_TOOLS`) تعریف شده و توزیع آن‌ها به‌صورت مرکزی در `support.agents.execute_tool` انجام می‌شود؛ پیاده‌سازی‌ها در `support/tools.py` هستند (بازیابی به `support/rag.py` واگذار شده است).

در مجموع **شش ابزار** وجود دارد:

- پنج ابزار در `SUPPORT_TOOLS` برای Mira: `get_order_details`، `get_refund_history`، `check_delivery_status`، `escalate_to_manager` و `search_knowledge_base`.
- یک ابزار در `RISK_TOOLS` برای عامل ریسک: `get_customer_risk_profile`.

## نحوهٔ اجرای فراخوانی ابزار

1. تابع `run_support_agent` تا ۸ دور و تابع `run_risk_agent` تا ۴ دور دستور `ollama.chat(..., tools=SUPPORT_TOOLS/RISK_TOOLS)` را اجرا می‌کنند.
2. اگر پاسخ شامل `response.message.tool_calls` باشد، عامل پیام دستیار را به تاریخچهٔ محلی می‌افزاید و هر فراخوانی را به‌ترتیب اجرا می‌کند.
3. هر فراخوانی با مجموعهٔ `allowed_tools` همان عامل سنجیده می‌شود:
   - پشتیبانی: `get_order_details`، `get_refund_history`، `check_delivery_status`، `escalate_to_manager`، `search_knowledge_base`.
   - ریسک: فقط `get_customer_risk_profile`.
4. تابع `execute_tool(tool_name, tool_input, user, order, conversation_messages, conversation)`:
   - اگر `user is None` باشد، `ValueError("Authenticated customer is required.")` می‌اندازد.
   - مقدار `tool_input = tool_input or {}` را اعمال می‌کند.
   - بر اساس نام ابزار توزیع می‌کند و `user_id=user.id` را از کاربر احراز هویت‌شدهٔ Django تزریق می‌کند، هرگز از ورودی مدل.
   - نام ناشناس را با `ValueError(f"Unknown tool: {tool_name}")` رد می‌کند.
5. نتیجهٔ پایتونی با `json.dumps(result, ensure_ascii=False, default=str)` سریال و به‌صورت پیام `{"role": "tool", "tool_name": tool_name, "content": serialized_string}` برای دور بعدی Ollama اضافه می‌شود.
6. در حلقه‌های عامل، خطاهای طرح‌واره/اعتبارسنجی/اجرا گرفته شده و به نتیجهٔ ابزار `{"success": False, "error": str(error)}` تبدیل می‌شوند تا مدل بتواند پاسخ دهد یا دوباره تلاش کند. فراخوانی‌ها و نتایج در `AgentLog` (`TOOL_CALL` / `TOOL_RESULT`) ثبت می‌شوند.

همهٔ پارامترهای مشخص‌شده در طرح‌واره‌های JSON اجباری‌اند؛ هیچ ابزاری پارامتر اختیاری در طرح‌واره ندارد. دو ابزار `get_refund_history` و `get_customer_risk_profile` شیء آرگومان خالی می‌گیرند (`required: []`).

---

## ۱. `get_order_details`

**منبع:** پیاده‌سازی در `support/tools.py:get_order_details(order_id, user_id)`، توزیع در `execute_tool`؛ طرح‌واره در `SUPPORT_TOOLS`.

**توضیح (عین متن طرح‌واره):**

> Retrieve order details for the authenticated customer. Use this whenever order information is required.

**هدف:** خواندن یک سفارش متعلق به مشتری احراز هویت‌شده و برگرداندن فیلدهای لازم برای پرسش‌های اطلاعات/وضعیت سفارش. این ابزار با پرس‌وجوی همزمان `id` و `user_id` مالکیت را اعمال می‌کند و فقط `order.product_name` را برمی‌گرداند، نه جزئیات مدل مرتبط `Product` را.

### طرح‌وارهٔ ورودی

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

| نام | نوع | اجباری | توضیح |
|---|---|---|---|
| `order_id` | integer | بله | شناسهٔ سفارش برای بازیابی. مقدار `user_id` توسط `execute_tool` از `user.id` تزریق می‌شود و مدل آن را نمی‌دهد. |

### ساختار خروجی

در موفقیت:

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

| کلید | منبع/توضیح |
|---|---|
| `success` | در صورت یافتن سفارش `True`. |
| `order_id` | مقدار `order.id` (عدد صحیح). |
| `product_name` | رشتهٔ `order.product_name`. |
| `amount` | مقدار `str(order.amount)` (نمایش رشته‌ای Decimal در پایتون، مثلاً `"1250.00"`). |
| `status` | مقدار خام `order.status` (مثلاً `"pending"`، `"dispatched"`، `"delivered"`، `"cancelled"`)، نه برچسب نمایشی. |
| `carrier` | مقدار `order.carrier` (می‌تواند `null` باشد). |
| `tracking_number` | مقدار `order.tracking_number`. |
| `delivery_address` | مقدار `order.delivery` (می‌تواند `null` باشد). |
| `ordered_on` | خروجی `order.created_at.strftime("%d %b %Y")` (اختصار ماه انگلیسی صرف‌نظر از زبان). |
| `days_since_order` | عدد صحیح `(timezone.now() - order.created_at).days`. |

### منطق اجرا

```python
try:
    order = Order.objects.get(id=order_id, user_id=user_id)
    return {
        "success": True,
        "order_id": order.id,
        "product_name": order.product_name,
        "amount": str(order.amount),
        "status": order.status,
        "carrier": order.carrier,
        "tracking_number": order.tracking_number,
        "delivery_address": order.delivery,
        "ordered_on": order.created_at.strftime("%d %b %Y"),
        "days_since_order": (timezone.now() - order.created_at).days,
    }
except Order.DoesNotExist:
    return {
        "success": False,
        "error": "Order not found or does not belong to this customer.",
    }
```

### رفتار خطا

- **نبودن سفارش یا تعلق به کاربر دیگر**: استثنای `Order.DoesNotExist` گرفته شده و دیکشنری زیر با `success: false` برگردانده می‌شود؛ ابزار بین «وجود ندارد» و «مال شما نیست» تفاوتی نمی‌گذارد.
- **نبودن `order_id` در آرگومان‌ها**: `execute_tool` پیش از فراخوانی تابع مقدار `tool_input["order_id"]` را می‌خواند و `KeyError` می‌اندازد؛ حلقهٔ عامل آن را می‌گیرد و `{"success": False, "error": "'order_id'"}` (صورت رشته‌ای استثنا) را به مدل می‌دهد.
- **نوع/مقدار نامعتبر `order_id`**: اگر رشتهٔ غیرعددی یا مقدار نامعتبر به `get()` جنگو برسد، `ValueError`/`TypeError` به حلقهٔ عامل منتشر می‌شود و به‌عنوان نتیجهٔ خطای ابزار برگردانده می‌شود؛ داخل `get_order_details` گرفته نمی‌شود.
- **خطاهای پایگاه داده** داخل تابع گرفته نمی‌شوند و به حلقه می‌رسند.

### نمونهٔ فراخوانی و خروجی

فراخوانی تابع توسط مدل:

```json
{
  "name": "get_order_details",
  "arguments": {"order_id": 12}
}
```

تابع `execute_tool` دستور `tools.get_order_details(order_id=12, user_id=<شناسهٔ کاربر احراز هویت‌شده>)` را اجرا می‌کند.

خروجی عدم یافتن:

```json
{
  "success": false,
  "error": "Order not found or does not belong to this customer."
}
```

---

## ۲. `get_refund_history`

**منبع:** پیاده‌سازی در `support/tools.py:get_refund_history(user_id)`، توزیع در `execute_tool`؛ طرح‌واره در `SUPPORT_TOOLS`.

**توضیح (عین متن طرح‌واره):**

> Retrieve refund requests and their statuses for the authenticated customer.

**هدف:** برگرداندن ردیف‌های `RefoundRequest` مشتری احراز هویت‌شده به ترتیب جدیدترین، همراه با شناسهٔ سفارش، نام محصول، توضیح، وضعیت، تاریخ درخواست و پرچم ثابت `rejection_reason_available: False`.

### طرح‌وارهٔ ورودی

```json
{
  "type": "object",
  "properties": {},
  "required": []
}
```

**پارامترها:** هیچ. مدل شیء آرگومان خالی (یا `{}`) می‌فرستد. مقدار `user_id` از `user.id` تزریق می‌شود.

### ساختار خروجی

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

| کلید | توضیح |
|---|---|
| `user_id` | مقدار `user.id`. |
| `total_refund_requests` | مقدار `len(history)` برای این پرس‌وجو. |
| `history` | فهرست مرتب بر اساس `-created_at`. هر ورودی: `order_id` (`refund.order.id`)، `product` (`refund.order.product_name`)، `description` (`refund.description`)، `status` (مقدار خام `pending`/`approved`/`delivered`/`denied`/`cancelled`)، `requested_on` (`created_at.strftime("%d %b %Y")`) و `rejection_reason_available` همیشه `False` (توضیح کد منبع می‌گوید مدل فیلد جداگانهٔ دلیل رد ندارد). |

حتی وقتی کاربر درخواست بازپرداختی ندارد، ساختار خروجی چنین است:

```json
{"user_id": 12, "total_refund_requests": 0, "history": []}
```

### منطق اجرا

```python
refunds = (
    RefoundRequest.objects
    .filter(user_id=user_id)
    .select_related("order")
    .order_by("-created_at")
)
# ساخت ورودی‌های history برای هر refund
return {"user_id": user_id, "total_refund_requests": len(history), "history": history}
```

### رفتار خطا

- خطای `KeyError` مربوط به آرگومان در خود ابزار ممکن نیست (هیچ آرگومانی نمی‌خواند).
- استثناهای پایگاه داده به حلقهٔ عامل منتشر شده و به نتیجهٔ ابزار `{"success": False, "error": ...}` تبدیل می‌شوند.
- **هشدار داده‌ای**: فیلتر فقط بر اساس `RefoundRequest.user_id` است و `refund.order.user_id` بررسی نمی‌شود. چون ۱۹ مورد از ۲۰ رکورد بازپرداخت در هر دو fixture ارسالی به سفارش متعلق به کاربر fixture دیگری متصل‌اند، نتیجهٔ ابزار برای کاربران fixture می‌تواند شناسه و نام محصول سفارش مشتری دیگری را شامل شود. این مشکل یکپارچگی داده/مدل است که در [سفارش‌ها](orders.md) و [پایگاه داده](database.md) توضیح داده شده است.

### نمونهٔ فراخوانی و خروجی

```json
{
  "name": "get_refund_history",
  "arguments": {}
}
```

خروجی وقتی رکوردی وجود ندارد:

```json
{"user_id": 12, "total_refund_requests": 0, "history": []}
```

---

## ۳. `check_delivery_status`

**منبع:** پیاده‌سازی در `support/tools.py:check_delivery_status(tracking_number, user_id)`، توزیع در `execute_tool`؛ طرح‌واره در `SUPPORT_TOOLS`.

**توضیح (عین متن طرح‌واره):**

> Retrieve shipment tracking information for the authenticated customer's order.

**هدف:** یافتن جدیدترین ردیف `Tracking` برای سفارشی با شمارهٔ رهگیری داده‌شده که متعلق به مشتری احراز هویت‌شده است و برگرداندن آخرین وضعیت، موقعیت، مدت زمان، تحویل برآوردی و دلیل تأخیر.

### طرح‌وارهٔ ورودی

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

| نام | نوع | اجباری | توضیح |
|---|---|---|---|
| `tracking_number` | string | بله | شمارهٔ رهگیری سفارش. مقدار `user_id` از `user.id` تزریق می‌شود. |

### ساختار خروجی

در صورت یافتن:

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

| کلید | توضیح |
|---|---|
| `success` | اگر ردیف رهگیری یافت شود `True`. |
| `status` | مقدار `tracking.status or "N/A"` — مقدار خام گزینه‌ها، نه برچسب نمایشی. |
| `last_location` | مقدار `tracking.location or "N/A"`. |
| `last_update` | اگر `created_at` موجود باشد `f"{(timezone.now() - tracking.created_at).days} days ago"` و در غیر این صورت `"N/A"`. این مقدار بر اساس زمان ساخت ردیف رهگیری است، نه فیلد زمان رویداد جداگانه. |
| `estimated_delivery` | در صورت وجود `timezone.localtime(tracking.estimated_delivery).strftime("%Y-%m-%d %H:%M")`، در غیر این صورت `"N/A"`. |
| `delay_reason` | مقدار `tracking.delay_reason or "N/A"`. |

در صورت عدم یافتن (کلید `error` وجود ندارد، فقط `success: false` و مقادیر جای‌گزین):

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

### منطق اجرا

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
    return {
        "success": False,
        "status": "N/A",
        "last_location": "N/A",
        "last_update": "N/A",
        "estimated_delivery": "N/A",
        "delay_reason": "N/A",
    }
return {
    "success": True,
    "status": tracking.status or "N/A",
    "last_location": tracking.location or "N/A",
    "last_update": (
        f"{(timezone.now() - tracking.created_at).days} days ago"
        if tracking.created_at else "N/A"
    ),
    "estimated_delivery": (
        timezone.localtime(tracking.estimated_delivery).strftime("%Y-%m-%d %H:%M")
        if tracking.estimated_delivery else "N/A"
    ),
    "delay_reason": tracking.delay_reason or "N/A",
}
```

چون مدل `Tracking` چند ردیف برای هر سفارش را مجاز می‌داند، `order_by("-created_at").first()` جدیدترین ردیف را انتخاب می‌کند. مالکیت از طریق `order__user_id=user_id` اعمال می‌شود.

### رفتار خطا

- نبودن `tracking_number` در آرگومان‌ها در `execute_tool` باعث `KeyError` می‌شود (`tool_input["tracking_number"]`)؛ حلقهٔ عامل آن را می‌گیرد و به‌عنوان نتیجهٔ خطای ابزار به مدل می‌فرستد.
- نبودن ردیف رهگیری برای این کاربر دیکشنری غیرخطای جای‌گزین بالا را برمی‌گرداند (`success: false`) تا مدل بتواند به مشتری بگوید رهگیری یافت نشد.
- استثناهای پایگاه داده/ORM به حلقه منتشر شده و به نتیجهٔ خطای ابزار تبدیل می‌شوند.

### نمونهٔ فراخوانی و خروجی

```json
{
  "name": "check_delivery_status",
  "arguments": {"tracking_number": "TRK2612000042"}
}
```

خروجی موفق: JSON بالا. خروجی عدم یافتن: JSON جای‌گزین بالا.

---

## ۴. `search_knowledge_base`

**منبع:** طرح‌واره در `SUPPORT_TOOLS`؛ توزیع، تابع `support/tools.py:rag_knowledge(query)` را صدا می‌زند که به `support/rag.py:search_knowledge_base(query)` می‌رسد.

**توضیح (عین متن طرح‌واره):**

> Search the ShadRAG knowledge base for accurate information from ShadRAG AC company documents, including refund policy, warranty policy, warranty coverage, warranty claims, refund eligibility, and product FAQs. Use this tool whenever the customer asks about company policies, warranty conditions, product specifications, product features, or general product information that requires company documentation. Do not guess or answer policy-related questions from memory.

**هدف:** انجام پرس‌وجوی شباهت برداری در مجموعهٔ `shadrag` ساخته‌شده از `docs/policy/*.pdf` و برگرداندن سه قطعهٔ برتر به‌صورت متن ساده.

### طرح‌وارهٔ ورودی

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

| نام | نوع | اجباری | توضیح |
|---|---|---|---|
| `query` | string | بله | متن جستجوی زبان طبیعی که مستقیماً به `collection.query(query_texts=[query], n_results=3)` در ChromaDB می‌رود. |

### ساختار خروجی

تابع `search_knowledge_base(query)` در `support/rag.py` یک رشته برمی‌گرداند. پوشش `rag_knowledge(query)` آن را در دیکشنری با کلید `result` قرار می‌دهد:

```json
{
  "result": "متن قطعه ۱...\n\nمتن قطعه ۲...\n\nمتن قطعه ۳..."
}
```

در صورت نبود سند:

```json
{
  "result": "No relevant information found in company documents."
}
```

هیچ امتیاز شباهت، نام فایل، شماره صفحه یا فیلد فراداده‌ای در خروجی وجود ندارد.

### منطق اجرا

- `tools.rag_knowledge(query)` → `{"result": search_knowledge_base(query)}`.
- `rag.search_knowledge_base(query)` دستور `collection.query(query_texts=[query], n_results=3)` را اجرا و مقادیر `results["documents"][0]` را با `"\n\n"` به هم متصل می‌کند، یا اگر فهرست سند خالی باشد رشتهٔ نبود اطلاعات را برمی‌گرداند.
- مقداردهی مجموعه/تابع برداری ChromaDB هنگام import شدن `support.rag` رخ می‌دهد: `PersistentClient(path="./chromadb")`، `DefaultEmbeddingFunction()` و `get_or_create_collection(name="shadrag", ...)`.

### رفتار خطا

- نبودن `query` در آرگومان‌ها در `execute_tool` باعث `KeyError` می‌شود (`tool_input["query"]`)؛ حلقهٔ عامل آن را گرفته و به‌عنوان نتیجهٔ خطای ابزار به مدل برمی‌گرداند.
- نبود نتیجهٔ شباهت، دیکشنری با ساختار موفقیت و رشتهٔ `"No relevant information found in company documents."` برمی‌گرداند؛ با `success: false` علامت‌گذاری نمی‌شود.
- استثناهای پرس‌وجو/برداری ChromaDB در `rag.py` گرفته نمی‌شوند و از `rag_knowledge` به حلقهٔ عامل می‌رسند که آن را به `{"success": False, "error": str(exc)}` تبدیل و `tool_execution_exception` را ثبت می‌کند.
- وابستگی زمان اجرا به مجموعهٔ پر و سازگار `./chromadb`؛ [RAG](rag.md) و [عیب‌یابی](troubleshooting.md) را ببینید.

### نمونهٔ فراخوانی و خروجی

```json
{
  "name": "search_knowledge_base",
  "arguments": {"query": "What is the standard refund window?"}
}
```

خروجی (نمونهٔ توضیحی از متن قطعات پیوسته بر اساس PDFهای سیاست):

```json
{
  "result": "Refund Policy — Knowledge Base ... Standard Refund Period ... within 30 days of delivery ...\n\n..."
}
```

---

## ۵. `escalate_to_manager`

**منبع:** طرح‌واره در `SUPPORT_TOOLS`؛ شاخهٔ توزیع در `support.agents.execute_tool` اعتبارسنجی می‌کند و `run_manager_agent` (`support/agents.py`) را صدا می‌زند.

**توضیح (عین متن طرح‌واره):**

> Escalate a complete customer case to the senior AI manager. For refund requests, the customer's specific reason must be collected first. A generic request for a refund is NOT a refund reason. Include the customer's actual reason in customer_reason. The application validates that the reason was actually provided by the customer. An explicit request to speak with a manager is an exception.

**هدف:** اجازه دادن به Mira برای درخواست تصمیم مدیریتی دربارهٔ پروندهٔ مشتری. برنامه به‌طور مستقل اعتبارسنجی می‌کند که ارجاع مجاز است و سپس عامل مدیر را اجرا می‌کند که خودش عامل ریسک را اجرا و تصمیم متنی برمی‌گرداند.

### طرح‌وارهٔ ورودی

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

| نام | نوع | اجباری | توضیح |
|---|---|---|---|
| `case_summary` | string | بله در طرح‌واره | خلاصهٔ کامل پرونده که به پرامپت عامل مدیر می‌رود. `execute_tool` آن را با `.get("case_summary", "")` می‌خواند؛ حذف کلید باعث `KeyError` نمی‌شود و رشتهٔ خالی می‌شود. |
| `customer_reason` | string | بله در طرح‌واره | دلیل ادعایی مشتری که در برابر مکالمه اعتبارسنجی می‌شود؛ اگر مشتری دلیلی نداده باشد می‌تواند خالی باشد. با `.get(..., "")` خوانده می‌شود. |

### اعتبارسنجی پیش از ارجاع

تابع `execute_tool` نیازمند وجود آرگومان‌های `order` و `conversation_messages` است؛ اگر `order is None` باشد `ValueError("Order is required for escalation.")` و اگر `conversation_messages is None` باشد `ValueError("Conversation context is required.")` می‌اندازد. حلقهٔ پشتیبانی همیشه هر دو را می‌فرستد. اعتبارسنجی سپس دو مقدار را محاسبه می‌کند:

1. `explicit_manager_request = is_explicit_manager_request(conversation_messages)`:
   - پیام‌های با نقش `user` را بررسی می‌کند، متن را نرمال (`lower().strip()` و فشرده‌سازی فاصله‌ها) می‌کند و با الگوهای ثابت انگلیسی/فارسی تطبیق می‌دهد: `\bmanager\b`، `\bsupervisor\b`، `\bhuman support\b`، `\bhuman agent\b`، `\breal person\b`، `\bspeak to a person\b`، `\btalk to a person\b`، `\bspeak with someone\b`، `\btalk to someone\b`، `\bmanager please\b`، `\bcall your manager\b`، و عبارات فارسی شامل `مدیر`، `سرپرست`، `اپراتور انسانی`، `پشتیبان انسانی` و `مسئول پشتیبانی`.
   - کل تاریخچهٔ گفتگو را می‌گردد، نه فقط آخرین پیام را.
2. `valid_customer_reason = has_customer_provided_refund_reason(conversation_messages, customer_reason)`:
   - اگر `customer_reason` نرمال‌شده خالی یا کوتاه‌تر از ۵ کاراکتر باشد، `False` می‌دهد.
   - اگر `customer_reason` نرمال‌شده شامل هر یک از عبارت‌های عمومی فهرست ثابت باشد، `False` می‌دهد. فهرست دقیق: `"i want a refund"`, `"i wanna refund"`, `"i want my money back"`, `"i wanna get refund"`, `"give me my money"`, `"get my money"`, `"refund my money"`, `"i need a refund"`, `"i want to return it"`, `"give me refund"`, `"refund please"`, `"پولم رو پس بده"`, `"پولم را پس بده"`, `"میخوام پولم رو پس بگیرم"`, `"می خواهم پولم را پس بگیرم"`, `"درخواست بازپرداخت دارم"`. این بررسی زیررشته‌ای است (`generic in reason_norm`)، بنابراین دلیلی که عبارت عمومی را نیز در خود داشته باشد رد می‌شود.
   - تنها زمانی `True` می‌دهد که دلیل نرمال‌شده به‌صورت زیررشته در حداقل یکی از پیام‌های کاربر نرمال‌شده در گفتگو وجود داشته باشد.

اگر هیچ‌یک از دو شرط برقرار نباشد، `execute_tool` نتیجهٔ مسدودشدهٔ زیر را **بدون اجرای عامل مدیر** برمی‌گرداند:

```json
{
  "success": false,
  "escalation_blocked": true,
  "reason": "CUSTOMER_REFUND_REASON_REQUIRED",
  "message": "Manager escalation was blocked because the customer has not provided a specific refund reason. Ask the customer why they want a refund. Do not call the manager again until the customer provides a specific reason."
}
```

در صورت مجاز بودن، `execute_tool` این فراخوانی را انجام می‌دهد:

```python
return run_manager_agent(
    case_summary=case_summary,
    user=user,
    order=order,
    conversation=conversation,
)
```

نکته: `customer_reason` اعتبارسنجی می‌شود اما به‌عنوان آرگومان جداگانه به `run_manager_agent` **فرستاده نمی‌شود**؛ فقط `case_summary` پاس داده می‌شود. پرامپت به مدل می‌گوید دلیل واقعی مشتری را در `case_summary` بگنجاند.

### ساختار خروجی

در ارجاع مسدودشده، دیکشنری ساخت‌یافتهٔ بالا برگردانده می‌شود.

در ارجاع مجاز، مقدار برگشتی همان رشتهٔ خام تولیدشده توسط `run_manager_agent` است: گزارشی از عامل مدیر که پرامپتش انتظار فیلدهایی مانند Decision، Case Assessment، Reason، Instructions for Mira و Customer Message Guidance را دارد. کد منبع این رشته را به طرح‌وارهٔ JSON یا enum تبدیل نمی‌کند؛ رشته به‌صورت محتوای JSON tool message سریال می‌شود. نمونهٔ خروجی مجاز (قالب‌بندی توضیحی):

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

هیچ رکورد کسب‌وکاری توسط این ابزار تغییر نمی‌کند: تصمیم مدیر در `AgentLog` (`event_type="manager"`) ثبت و به Mira برگردانده می‌شود و در `RefoundRequest.status` نوشته نمی‌شود.

### سازوکار داخلی مدیر و ریسک که این ابزار فعال می‌کند

- `run_manager_agent` رویدادهای مدیر را ثبت می‌کند، سپس `tools.get_order_details(order_id=order.id, user_id=user.id)` و `tools.get_refund_history(user_id=user.id)` را مستقیماً به‌صورت توابع پایتونی صدا می‌زند و داده‌ها را ثبت می‌کند، و بعد `run_risk_agent(user, case_summary, conversation)` را فراخوانی می‌کند.
- عامل ریسک یک حلقهٔ ابزار جداگانه با Ollama اجرا می‌کند (حداکثر `MAX_RISK_TOOL_ROUNDS = 4`) که فقط به `get_customer_risk_profile` محدود است، رویدادهای ریسک را ثبت می‌کند و رشتهٔ گزارش سطح ریسک برمی‌گرداند.
- عامل مدیر یک‌بار Ollama را با `MANAGER_SYSTEM_PROMPT` و داده‌های جمع‌آوری‌شدهٔ سفارش/بازپرداخت/ریسک و بدون `tools` صدا می‌زند.
- اگر فراخوانی Ollama عامل مدیر خطا بدهد، استثنا در `manager_agent_error` ثبت شده و دوباره پرتاب می‌شود؛ حلقهٔ ابزار عامل پشتیبانی آن را گرفته و به‌عنوان نتیجهٔ خطای ابزار به Mira برمی‌گرداند.

### رفتار خطا

- `order is None` → `ValueError("Order is required for escalation.")` → گرفته‌شده در حلقهٔ عامل → نتیجهٔ خطای ابزار.
- `conversation_messages is None` → `ValueError("Conversation context is required.")` → گرفته‌شده در حلقهٔ عامل → نتیجهٔ خطای ابزار.
- شکست اعتبارسنجی → دیکشنری مسدودشده (نه استثنا؛ مدل باید دلیل را از مشتری بپرسد).
- خطای مدیر/مدل → دوباره پرتاب و در حلقهٔ پشتیبانی به‌صورت `{"success": False, "error": str(error)}` گرفته می‌شود؛ `AgentLog` خطای مدیر را ثبت می‌کند.
- جستجوهای سفارش/بازپرداخت در `run_manager_agent` ممکن است خودشان دیکشنری خطا برگردانند یا ثبت خطا کنند؛ پرامپت مدیر هر خروجی این فراخوانی‌ها را دریافت می‌کند.

### نمونهٔ فراخوانی و خروجی

فراخوانی تابع توسط مدل (پس از درخواست صریح مشتری برای مدیر یا ارائهٔ دلیل مشخصی که با پیام او تطابق دارد):

```json
{
  "name": "escalate_to_manager",
  "arguments": {
    "case_summary": "Customer reports delivered split AC is not cooling and requests a refund.",
    "customer_reason": "The unit stopped cooling two days after delivery."
  }
}
```

خروجی مجاز، گزارش متنی عامل مدیر است؛ خروجی مسدودشده دیکشنری `CUSTOMER_REFUND_REASON_REQUIRED` در بالا است.

**ملاحظهٔ اعتبارسنجی زمان اجرا (تأییدنشده):** فهرست `conversation_messages` شامل دیکشنری‌های ساده به‌همراه شیء `Message` برگشتی Ollama برای پیام‌های tool_call دستیار است. توابع اعتبارسنجی روی هر عضو `.get("role")` را صدا می‌زنند. در محیط بررسی این مستندات بستهٔ `ollama` نصب نبود، بنابراین پشتیبانی شیء `Message` از `.get` در نسخهٔ نصب‌شدهٔ شما بررسی نشده است؛ اگر پشتیبانی نکند، اعتبارسنجی ارجاع ممکن است استثنا بدهد که حلقهٔ پشتیبانی آن را به‌عنوان خطای ابزار مدیریت می‌کند.

---

## ۶. `get_customer_risk_profile`

**منبع:** پیاده‌سازی در `support/tools.py:get_customer_risk_profile(user_id)`، توزیع در `execute_tool`؛ طرح‌واره در `RISK_TOOLS`.

**توضیح (عین متن طرح‌واره):**

> Retrieve verified order and refund statistics for the authenticated customer. Must be called before making a risk assessment.

**هدف:** دادن آمار واقعی تعداد سفارش‌ها، درخواست‌های بازپرداخت، درخواست‌های ۹۰ روز اخیر، شمارش هر وضعیت بازپرداخت و نسبت درخواست بازپرداخت به سفارش برای کاربر احراز هویت‌شده. این ابزار فقط در `RISK_TOOLS` و مجموعهٔ `allowed_tools` عامل ریسک قرار دارد؛ حلقهٔ ابزار پشتیبانی Mira آن را مجاز نمی‌داند.

### طرح‌وارهٔ ورودی

```json
{
  "type": "object",
  "properties": {},
  "required": []
}
```

**پارامترها:** هیچ (`{}`). مقدار `user_id` توسط `execute_tool` از `user.id` تزریق می‌شود.

### ساختار خروجی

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

معنای فیلدها بر اساس کد:

- `total_orders`: مقدار `Order.objects.filter(user_id=user_id).count()`.
- `total_refund_requests`: مقدار `RefoundRequest.objects.filter(user_id=user_id).count()`.
- `recent_90_days_refund_requests`: درخواست‌های بازپرداخت با `created_at >= timezone.now() - timedelta(days=90)` با هر وضعیتی.
- `refund_requests_by_status`: پنج شمارش جداگانه برای `denied`، `pending`، `approved`، `delivered` و `cancelled`.
- `refund_request_to_order_ratio`: اگر `total_orders` غیرصفر باشد `round(total_refund_requests / total_orders, 2)`، در غیر این صورت عدد صحیح `0`.
- `important_note`: رشتهٔ توضیحی ثابت بالا.

### منطق اجرا

```python
refunds = RefoundRequest.objects.filter(user_id=user_id)
orders = Order.objects.filter(user_id=user_id)
now = timezone.now()
recent_refunds = refunds.filter(created_at__gte=now - timedelta(days=90)).count()
# شمارش جداگانه برای هر وضعیت...
# محاسبهٔ شرطی نسبت...
return { ...کلیدهای بالا... }
```

### رفتار خطا

- هیچ آرگومان ورودی برای اعتبارسنجی وجود ندارد؛ آرگومان‌های خالی/اضافی در داخل ابزار خطا نمی‌دهند.
- استثناهای پایگاه داده به حلقهٔ ابزار عامل ریسک منتشر شده و در آنجا به نتیجهٔ ابزار `{"success": False, "error": ...}` با گزارش `risk_tool_execution_exception` تبدیل می‌شوند.
- دسترسی با `user_id` کاربر احراز هویت‌شده محدود می‌شود. نقطهٔ پایانی HTTP مستقیمی این ابزار را در معرض قرار نمی‌دهد؛ فقط از طریق حلقهٔ ابزار عامل ریسک (و `execute_tool` اگر از کد پایتون با کاربر صدا زده شود) قابل دسترسی است.
- چون شمارش‌ها بر اساس `RefoundRequest.user_id` فیلتر می‌شوند، رکوردهای بازپرداخت fixture با مالک سفارش ناسازگار همچنان در آمار کاربر `RefoundRequest.user` شمرده می‌شوند.

### نمونهٔ فراخوانی و خروجی

```json
{
  "name": "get_customer_risk_profile",
  "arguments": {}
}
```

خروجی موفق: همان شیء JSON بالا.

---

## ماتریس ابزار و عامل

| ابزار | عامل پشتیبانی (`SUPPORT_TOOLS`) | عامل ریسک (`RISK_TOOLS`) | عامل مدیر | لایهٔ زیرین |
|---|---|---|---|---|
| `get_order_details` | مجاز | غیرمجاز | فراخوانی مستقیم پایتونی در `run_manager_agent` | ORM SQLite (`Order`) |
| `get_refund_history` | مجاز | غیرمجاز | فراخوانی مستقیم پایتونی در `run_manager_agent` | ORM SQLite (`RefoundRequest`) |
| `check_delivery_status` | مجاز | غیرمجاز | فراخوانی نمی‌شود | ORM SQLite (`Tracking`) |
| `search_knowledge_base` | مجاز | غیرمجاز | فراخوانی نمی‌شود | ChromaDB (`support.rag`) |
| `escalate_to_manager` | مجاز با اعتبارسنجی | غیرمجاز | — | اعتبارسنجی + `run_manager_agent` + `run_risk_agent` |
| `get_customer_risk_profile` | غیرمجاز | مجاز | مستقیماً فراخوانی نمی‌شود؛ گزارش ریسک در پرامپت مدیر قرار می‌گیرد | ORM SQLite (`Order`، `RefoundRequest`) |

خود عامل مدیر حلقهٔ ابزار LLM ندارد؛ نتایج دو جستجوی مستقیم پایتونی و گزارش ریسک به‌عنوان زمینهٔ پرامپت به آن داده می‌شود و باید تصمیم متنی برگرداند.

## نکات سریال‌سازی و گزارش‌گیری ابزارها

- نتایج ابزار برای محتوای پیام و داده‌های `AgentLog` با `json.dumps(..., ensure_ascii=False, default=str)` سریال می‌شوند. فیلدهای `Decimal` در `get_order_details` از قبل به رشته تبدیل شده‌اند؛ مقادیر `datetime` در ابزارها قالب‌بندی رشته‌ای می‌شوند و `default=str` برای مقادیر غیرقابل‌سریال‌سازی جای‌گزین است.
- رویدادهای `AgentLog`:
  - عامل پشتیبانی: `tool_call_started` با `AgentLogEventType.TOOL_CALL`؛ `tool_execution_exception` و `tool_call_completed` با `AgentLogEventType.TOOL_RESULT`.
  - عامل ریسک: `risk_tool_call_started` با `AgentLogEventType.TOOL_CALL`؛ `risk_tool_execution_exception` و `risk_tool_call_completed` با `AgentLogEventType.TOOL_RESULT`.
  - جستجوهای مستقیم عامل مدیر: `manager_tool_call_started` با `AgentLogEventType.TOOL_CALL` (عامل `"Manager"`، نام ابزار و آرگومان‌ها)، `manager_tool_call_completed` با `AgentLogEventType.TOOL_RESULT` و `manager_internal_data_loaded` با `AgentLogEventType.MANAGER` شامل داده‌های ترکیبی سفارش/بازپرداخت.
- ماژول ثبت ابزار یا فرمان مدیریتی جداگانه وجود ندارد؛ طرح‌واره‌ها، مجموعه‌های مجاز و شاخه‌های `execute_tool` هنگام افزودن ابزار جدید باید دستی همگام شوند.
