# عامل هوش مصنوعی

لایهٔ هوش مصنوعی ShadRAG در `support/agents.py` قرار دارد؛ توابع دامنهٔ ابزارها در `support/tools.py` و بازیابی دانش برداری در `support/rag.py` پیاده‌سازی شده‌اند. برنامه سه عامل همکار را پیاده‌سازی می‌کند که همگی از ثابت مدل محلی Ollama یکسان استفاده می‌کنند:

```python
MODEL_NAME = "gemma4:e2b"
MAX_SUPPORT_TOOL_ROUNDS = 8
MAX_RISK_TOOL_ROUNDS = 4
```

| عامل | نقطهٔ ورود | نقش | ابزارها | فراخوانی مدل |
|---|---|---|---|---|
| Mira (پشتیبانی مشتری) | `run_support_agent(user, order, conversation)` | پشتیبانی مشتری برای سفارش، بازپرداخت، رهگیری و سیاست‌ها؛ تصمیم دربارهٔ زمان ارجاع | `SUPPORT_TOOLS` (۵ ابزار) | `ollama.chat(..., tools=SUPPORT_TOOLS)` تا ۸ دور |
| مدیر | `run_manager_agent(case_summary, user, order, conversation=None)` | بازبینی پرونده، سفارش، تاریخچهٔ بازپرداخت و گزارش ریسک؛ بازگرداندن تصمیم متنی | ندارد (دو فراخوانی مستقیم پایتونی `get_order_details` و `get_refund_history` پیش از مدل) | `ollama.chat(...)` یک‌بار، بدون tools |
| تحلیل‌گر ریسک | `run_risk_agent(user, case_summary, conversation=None)` | تحلیل مشاوره‌ای کلاهبرداری/ریسک با آمار تأییدشدهٔ سفارش و بازپرداخت | `RISK_TOOLS` (فقط `get_customer_risk_profile`) | `ollama.chat(..., tools=RISK_TOOLS)` تا ۴ دور |

عامل پاسخ‌گو به مشتری در پرامپت سیستمی، گزارش‌ها و قالب جزئیات گفتگو **Mira** نام دارد. دو ناسازگاری در کامنت‌ها/پرامپت‌ها وجود دارد: توضیح بخش در `support/agents.py` عبارت `# SUPPORT AGENT - MAYA` را دارد و پرامپت مدیر عنوان ورودی را `CASE SUMMARY PROVIDED BY MAYA` گذاشته، در حالی که در جای دیگر به `Mira` اشاره می‌کند. همچنین بخش دانش‌نامه در `SUPPORT_SYSTEM_PROMPT` از «official CoolBreeze AC company documents» نام می‌برد، در حالی که پروژه، قالب‌ها و PDFها از نام ShadRAG استفاده می‌کنند. این‌ها ناسازگاری نام در پرامپت/کامنت هستند، نه عامل‌های جداگانهٔ پیاده‌سازی‌شده.

## ارتباط `agents.py`، `tools.py` و `rag.py`

```text
support/views.py (chat)
   └─ run_support_agent را از support/agents.py import می‌کند
support/agents.py
   ├─ chat را از ollama import می‌کند
   ├─ tools (support/tools.py) را import می‌کند
   ├─ AgentLog، AgentLogEventType و Conversation را از support/models.py import می‌کند
   ├─ پرامپت‌ها، طرح‌واره‌های ابزار، execute_tool، توابع اعتبارسنجی/گزارش‌گیری و سه اجراکنندهٔ عامل را تعریف می‌کند
support/tools.py
   ├─ Order، RefoundRequest، Tracking و RefoundRequestStatusType را از orders/models.py import می‌کند
   ├─ search_knowledge_base را از support/rag.py import می‌کند
   └─ توابع get_order_details، get_refund_history، check_delivery_status، get_customer_risk_profile و rag_knowledge را پیاده‌سازی می‌کند
support/rag.py
   ├─ PdfReader از pypdf، chromadb و DefaultEmbeddingFunction را import می‌کند
   ├─ کلاینت و مجموعهٔ Chroma را هنگام import ماژول مقداردهی می‌کند
   └─ توابع chunk_text، load_documents و search_knowledge_base را پیاده‌سازی می‌کند
```

پیامدها:

- import شدن `support.agents` باعث import شدن `support.tools` و سپس `support.rag` می‌شود که `./chromadb` را فوراً باز می‌کند؛ راه‌اندازی ChromaDB عارضهٔ جانبی بارگذاری URL/راه‌اندازی است.
- `agents.py` مالک هماهنگی، پرامپت‌ها، اعتبارسنجی، فراخوانی مدل و گزارش‌گیری است؛ `tools.py` مالک دسترسی داده است و `rag.py` مالک ذخیره/بازیابی برداری. وابستگی چارچوب عامل دیگری جز `ollama` و کتابخانهٔ استاندارد پایتون وجود ندارد.

## پیکربندی مدل و یکپارچگی Ollama

- **زمان اجرا**: Ollama محلی از طریق `from ollama import chat` در `support/agents.py`.
- **مدل**: مقدار `MODEL_NAME = "gemma4:e2b"` برای Mira، مدیر و ریسک.
- **سبک فراخوانی**: همگام و غیرstreaming با `chat(model=MODEL_NAME, messages=..., tools=...)`. هیچ پارامتر `temperature`، `seed`، `num_ctx`، `keep_alive`، streaming callback یا timeout داده نمی‌شود. عامل مدیر `tools` را نمی‌فرستد؛ عامل‌های پشتیبانی و ریسک فهرست `SUPPORT_TOOLS`/`RISK_TOOLS` خود را می‌فرستند.
- **پیکربندی میزبان**: هیچ میزبان/پورت/URL در کد ShadRAG تنظیم نمی‌شود و متغیری مانند `OLLAMA_HOST` برای Ollama خوانده نمی‌شود؛ رفتار اتصال محلی پیش‌فرض بستهٔ `ollama` اعمال می‌شود.
- **پردازش پاسخ**: کد `response.message.tool_calls` و `response.message.content` را می‌خواند. فراخوانی‌ها از `tool_call.function.name` و `tool_call.function.arguments or {}` استخراج می‌شوند.

## مدیریت گفتگو و تاریخچهٔ پیام‌ها

### چرخهٔ درخواست/نما

تابع `support.views.chat(request, order_id)` (POST با JSON):

1. بدنهٔ JSON را با `json.loads(request.body)` تجزیه و `message = data.get("message")` را می‌خواند.
2. اگر پیام نبود/خالی باشد، HTTP 400 با `{"error": "empty message"}` برمی‌گرداند.
3. سفارش را با `get_object_or_404(Order, id=order_id, user=request.user)` می‌یابد.
4. دستور `conversation, created = Conversation.objects.get_or_create(user=user, order=order)` را اجرا می‌کند.
5. پیام کاربر را ذخیره می‌کند:

   ```python
   Message.objects.create(
       conversation=conversation,
       role=MessageRoleType.USER,
       content=user_message,
   )
   ```

6. تابع `reply = run_support_agent(user, order, conversation)` را صدا می‌زند.
7. پاسخ برگشتی را ذخیره می‌کند:

   ```python
   Message.objects.create(
       conversation=conversation,
       role=MessageRoleType.ASSISTANT,
       content=reply,
   )
   ```

8. پاسخ `JsonResponse({"reply": reply})` را برمی‌گرداند.

نمای `chat` فاقد `@login_required` و `@require_POST` است؛ middleware CSRF جنگو همچنان روی درخواست‌های POST مرورگر اعمال می‌شود. مسیر ثبت‌نام/streaming وجود ندارد. درخواست گفتگو تا پایان کل حلقهٔ عامل/ابزار/مدل باز می‌ماند. اگر `run_support_agent` استثنای پیش‌بینی‌نشده‌ای بدهد، `views.chat` بلوک try/except ندارد: پیام کاربر از قبل ذخیره شده، پیام دستیاری برای آن خطا ذخیره نمی‌شود و Django خطای سرور برمی‌گرداند.

### تاریخچهٔ بارگذاری‌شده توسط Mira

در ابتدای `run_support_agent`:

```python
conversation = Conversation.objects.get(id=conversation.id)

conversation_messages = []

for msg in conversation.messages.order_by("created_at"):
    conversation_messages.append({
        "role": msg.role,
        "content": msg.content,
    })
```

- همهٔ پیام‌های ذخیره‌شدهٔ گفتگو به ترتیب صعودی `created_at` بارگذاری می‌شوند. محدودیت توکن/کاراکتر، کوتاه‌سازی، خلاصه‌سازی یا پنجرهٔ لغزان وجود ندارد.
- پیام فعلی کاربر از قبل توسط `views.chat` ذخیره شده، بنابراین در این فهرست هست.
- نقش‌های ذخیره‌شده فقط `user` و `assistant` هستند (`MessageRoleType`). فراخوانی‌های ابزار، پیام‌های tool_call دستیار و داده‌های نتیجهٔ ابزار به‌عنوان ردیف `Message` **ذخیره نمی‌شوند**؛ فقط در طول همان درخواست به فهرست محلی `conversation_messages` افزوده می‌شوند. در پیام بعدی کاربر، مدل فقط متن‌های قبلی user/assistant را می‌بیند، نه رونوشت ابزارهای قبل را (هرچند کارکنان می‌توانند فعالیت ابزار را در `AgentLog` ببینند).
- فهرست اولیهٔ پیام‌های ذخیره‌شده به دیکشنری تبدیل می‌شود؛ پیام tool_call دستیاری که در طول حلقه افزوده می‌شود همان شیء `Message` برگشتی Ollama است که با دیکشنری‌های ساده در یک فهرست ترکیب می‌شود.
- محدودیت یکتایی برای `(Conversation.user, Conversation.order)` وجود ندارد؛ جریان عادی به `get_or_create` تکیه می‌کند و `orders.views.orders_detail` از `Conversation.objects.get(...)` با گرفتن فقط `DoesNotExist` استفاده می‌کند. گفتگوهای تکراری می‌توانند خطای جستجو ایجاد کنند.

### گزارش‌گیری و ردپای بازرسی

ردیف‌های `AgentLog` توسط توابع کمکی نوشته می‌شوند:

- `log_agent_event(conversation, event_type, message)`: اگر `conversation is None` باشد هشدار ثبت و `None` برمی‌گرداند؛ پیام‌های غیررشته‌ای با `json.dumps(..., ensure_ascii=False, default=str)` سریال می‌شوند؛ `AgentLog.objects.create(...)` در try/except قرار دارد تا خطای گزارش‌گیری جریان پشتیبانی را قطع نکند.
- `log_json_event(conversation, event_type, title, payload=None)`: `{"event": title}` به‌علاوهٔ `"data": payload` (در صورت وجود) ذخیره می‌کند.
- `get_tool_call_data(tool_call)`: فراخوانی‌ها را به `{"name": ..., "arguments": ...}` یا `{"tool_call": str(tool_call)}` تبدیل می‌کند.

انواع رویداد ذخیره‌شده (`AgentLogEventType`): `support`، `tool_call`، `tool_result`، `manager`، `risk` و `final`. کد پرامپت کامل سیستمی، تاریخچهٔ پیام‌ها، پاسخ‌های مدل، آرگومان/نتیجهٔ ابزارها، داده‌های مدیر/ریسک و پاسخ نهایی را ثبت می‌کند. این رکوردها می‌توانند محتوای مکالمه را داشته باشند و باید داده‌ای مخصوص staff در نظر گرفته شوند.

## معماری پرامپت سیستمی

سه پرامپت به‌صورت ثابت‌های چندخطی در `support/agents.py` هستند: `SUPPORT_SYSTEM_PROMPT`، `MANAGER_SYSTEM_PROMPT` و `RISK_SYSTEM_PROMPT`. پیام‌های سیستمی زمان اجرا با ترکیب ثابت و زمینهٔ پویای مشتری/سفارش ساخته می‌شوند.

### `SUPPORT_SYSTEM_PROMPT` (Mira)

هویت و مسئولیت‌ها:

- «You are Mira, an AI customer support agent at ShadRAG.»
- همیشه برای جمع‌آوری واقعیت از ابزارها استفاده کن؛ جزئیات سفارش، تاریخچهٔ بازپرداخت و وضعیت تحویل را بررسی کن؛ مسائل را در حد اختیار حل کن؛ هنگام نیاز به کمک مدیریتی ارجاع بده.

گردش کار بازپرداخت (در پرامپت اجباری اعلام شده):

1. وقتی مشتری درخواست بازپرداخت می‌کند، جزئیات سفارش و تاریخچهٔ بازپرداخت را بازیابی کن.
2. پیام‌های مشتری را برای یافتن دلیل مشخص بررسی کن؛ عبارات عمومی مانند «I want a refund»، «Give me my money back»، «I want my money» و «Refund my order» دلیل مشخص نیستند.
3. اگر دلیل مشخص نبود: بپرس چرا؛ `escalate_to_manager` را صدا نزن، ارزیابی ریسک نخواه، تصمیم بازپرداخت نگیر و منتظر پیام بعدی بمان.
4. پس از دریافت دلیل مشخص: دلیل واقعی را در خلاصهٔ پرونده بگنجان، `escalate_to_manager` را صدا بزن، منتظر پاسخ مدیر بمان و از دستورات او پیروی کن.

استثنا و قواعد ارجاع:

- درخواست صریح مدیر/سرپرست/پشتیبانی انسانی استثناست و اجازهٔ ارجاع بدون انتظار برای دلیل بازپرداخت را می‌دهد.
- زمان‌های ارجاع: درخواست صریح مدیر؛ جمع‌آوری دلیل بازپرداخت و نیاز به تصمیم؛ خارج بودن مسئله از اختیار؛ پیچیده/جنجالی/غیرعادی بودن پرونده؛ نارضایتی باقی‌ماندهٔ مشتری.
- در ارجاع، شناسهٔ مشتری، جزئیات مرتبط سفارش، تاریخچهٔ بازپرداخت، اطلاعات تحویل در صورت ارتباط، شکایت مشتری، دلیل بازپرداخت اعلام‌شده، تلاش‌های عیب‌یابی و علت نیاز به ارجاع را بگنجان. هرگز تصمیم مدیر را نساز و ادعا نکن مدیر انسانی تماس گرفته است.
- هرگز بازپرداخت را مستقل تأیید/رد نکن؛ تصمیم‌های بازپرداخت متعلق به مدیر است؛ پیش از تصمیم مدیر بازپرداخت را وعده نده؛ درخواست‌های ردشده یا اطلاعات ناقص مدرک تقلب نیستند.

قواعد دانش‌نامه:

- برای سیاست‌های بازپرداخت/شرایط، پوشش/مدت گارانتی، ادعاهای گارانتی، موارد پوشش‌داده‌شده/مستثنی، گارانتی کمپرسور، گارانتی PCB و قطعات الکترونیکی، پوشش نشت مایع مبرد، مشخصات/ویژگی‌های محصول، پرسش‌های استفاده از محصول یا هر سیاست/اطلاعات رسمی محصول، **باید** `search_knowledge_base` را صدا بزند.
- پرامپت می‌گوید دانش‌نامه شامل «official CoolBreeze AC company documents» شامل Refund Policy، Warranty Policy، Product FAQs و مستندات محصول است (ناسازگاری نام با ShadRAG).
- پیش از پاسخ به سؤال‌های مستندات جستجو کن، پرس‌وجوی دقیق بنویس، از اسناد بازیابی‌شده به‌عنوان منبع حقیقت استفاده کن، پوشش/شرایط را نساز، کل سند را تخلیه نکن، اطلاعات ناقص را صادقانه توضیح بده و در صورت نبود اطلاعات بگو اطلاعات در دسترس نیست.
- دانش‌نامه سیاست‌ها را توضیح می‌دهد اما به Mira اجازهٔ تأیید/رد بازپرداخت نمی‌دهد. هرگز تأیید یک ادعای گارانتی خاص را تضمین نکن مگر مدیر مجاز تصمیم گرفته باشد.

جمع‌آوری اطلاعات و سبک پاسخ:

- اطلاعات داخلی (تاریخچهٔ سفارش، درخواست‌های قبلی بازپرداخت/تصمیم‌ها/دلایل رد، رکوردهای پرداخت، رکوردهای تحویل، سوابق پشتیبانی داخلی) باید از ابزارها بیاید؛ هرگز برای اطلاعات داخلی شرکت از مشتری نپرس و دلیل تصمیم‌های قبلی را از او نخواه؛ اطلاعات غایب را نساز.
- اطلاعات مشتری (دلیل فعلی بازپرداخت، شرح مشکل محصول، جزئیاتی که در رکوردهای شرکت نیست) را می‌توان از مشتری پرسید.
- شخصیت: دوستانه، حرفه‌ای، صبور، شفاف، مختصر، همدل و بدون ایموجی.
- قواعد پاسخ به مشتری: فقط متن ساده، بدون Markdown، بدون متن پررنگ، بدون فهرست گلوله‌ای، حداکثر ۳ تا ۴ جمله، یک سؤال روشن در هر بار.

پیام سیستمی پویای افزوده‌شده در `run_support_agent`:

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

قواعد پویا به Mira می‌گویند فقط از شناسهٔ مشتری احراز هویت‌شده استفاده کند، هرگز شناسهٔ مشتری دیگری را به کار نبرد، برای اطلاعات سفارش از `get_order_details`، برای درخواست‌های بازپرداخت از `get_refund_history` و برای رهگیری از `check_delivery_status` استفاده کند، دلیل اولیهٔ بازپرداخت را بپرسد، بدون دلیل مشخص و بدون درخواست صریح مدیر ارجاع ندهد، توجه کند برنامه دلایل بازپرداخت را مستقل اعتبارسنجی می‌کند، فقط از `SUPPORT_TOOLS` استفاده کند، نام/پارامتر ابزار نسازد و هرگز تصمیم نهایی تأیید بازپرداخت/ادعای گارانتی نگیرد.

### `MANAGER_SYSTEM_PROMPT`

- هویت: مدیر ارشد پشتیبانی مشتری در ShadRAG؛ Mira پرونده‌ای را به او ارجاع داده است.
- مسئولیت‌ها: بازبینی خلاصهٔ کامل پرونده، اطلاعات تأییدشدهٔ سفارش، تاریخچهٔ بازپرداخت، تصمیم‌های قبلی و گزارش تحلیل‌گر ریسک؛ تصمیم بازپرداخت در صورت کفایت شواهد؛ ارائهٔ دستور روشن و عملی به Mira.
- گزینه‌های تصمیم: `APPROVE_REFUND`، `DENY_REFUND`، `REQUEST_CUSTOMER_INFORMATION`، `REQUEST_INTERNAL_INVESTIGATION` و `PROVIDE_SUPPORT_INSTRUCTIONS`.
- قواعد: تصمیم بر مبنای واقعیت‌های تأییدشده؛ نساختن/فرض نکردن اطلاعات غایب؛ توضیح استدلال؛ ارائهٔ اقدام مشخص برای Mira؛ ارزیابی ریسک مشاوره‌ای است؛ ریسک MEDIUM/HIGH به‌طور خودکار توجیه رد نیست؛ رد شدن درخواست‌های قبلی به‌تنهایی توجیه رد نیست؛ توجه به وضعیت سفارش و شکایت واقعی؛ تصمیم بدون شواهد کافی ممنوع؛ اشتباه نگرفتن درخواست تأییدشده با بازپرداخت تکمیل‌شده.
- قواعد جمع‌آوری اطلاعات بین رکوردهای داخلی و اطلاعات مشتری تفکیک می‌کنند؛ هرگز از مشتری رکورد داخلی نخواه؛ به Mira بگو اطلاعات داخلی غایب را بازیابی کند؛ اطلاعات غیرقابل‌بازیابی را صریح ناموجود اعلام کن؛ اطلاعات مشتری غایب را با پرسش مشخص از Mira دریافت کن.
- قالب خروجی موردانتظار: `Decision: [ONE DECISION OPTION]`، `Case Assessment:`، `Reason:`، `Instructions for Mira:` و `Customer Message Guidance:`.

پیام کاربری زمان اجرا برای مدل مدیر شامل شناسهٔ مشتری احراز هویت‌شده، `order_details` سریال‌شده از فراخوانی مستقیم، `refund_history` سریال‌شده، عبارت `CASE SUMMARY PROVIDED BY MAYA:` به‌همراه `case_summary`، `RISK ANALYST REPORT:` به‌همراه `risk_assessment` و یادآوری‌هایی دربارهٔ درخواست‌نکردن اطلاعات داخلی از مشتری، استفاده از رکوردهای پایگاه داده به‌عنوان منبع حقیقت، عدم فرض تقلب از اطلاعات غایب، عدم رد خودکار بر اساس امتیاز ریسک، مشخص‌کردن سؤال‌های مشتری و ناموجود بودن اطلاعات داخلی است. برچسب «MAYA» با نام «Mira» در جای دیگر ناسازگار است.

### `RISK_SYSTEM_PROMPT`

- هویت: تحلیل‌گر ارشد ریسک کلاهبرداری در ShadRAG؛ ارزیابی ریسک مشتری با اطلاعات تأییدشدهٔ سفارش و بازپرداخت؛ ارتباط با مشتری و تصمیم نهایی بازپرداخت بر عهدهٔ او نیست؛ گزارش او فقط به مدیر پشتیبانی می‌رسد.
- سطوح ریسک: `LOW`، `MEDIUM`، `HIGH` و `INSUFFICIENT DATA` با تعاریف موجود در پرامپت.
- قواعد انصاف/شواهد: هر ارزیابی بر شواهد استوار باشد؛ تاریخچه/تراکنش/آمار نسازد؛ از یک درخواست یا تعداد زیاد بازپرداخت به‌تنهایی تقلب نتیجه نگیرد؛ درخواست‌های ردشده مدرک تقلب نیستند و چند رد شدن به‌تنهایی نباید ریسک را بالا ببرد؛ بین درخواست‌شده/تأییدشده/ردشده/لغوشده/پردازش‌شده تفکیک کند؛ نسبت توصیفی است نه شاهد مستقل تقلب؛ اطلاعات ناقص مشکوک نیست؛ درخواست اولیهٔ بازپرداخت بدون توضیح طبیعی است؛ احساسات/زبان مشتری شاخص ریسک نیست؛ هرگز فقط به‌خاطر سطح ریسک رد را توصیه نکند و تصمیم نهایی نگیرد.
- قاعدهٔ ابزار: پیش از ارزیابی **باید** `get_customer_risk_profile` را صدا بزند؛ اطلاعات پایگاه داده منبع اصلی است؛ اعداد برگشتی را تغییر ندهد؛ در صورت خطای ابزار گزارش کند که پروفایل قابل بازیابی نبود.
- قالب خروجی: Risk Level، Customer Risk Profile، Verified Facts، Risk Signals، Positive Signals، Missing Information، Risk Assessment، Recommendation و Final Note («This assessment is advisory, not a final refund decision.»).

پیام سیستمی پویای ریسک شناسهٔ مشتری احراز هویت‌شده و قواعدی را می‌افزاید: باید ابزار را صدا بزند، شناسهٔ مشتری از برنامه می‌آید، هرگز شناسهٔ دیگری درخواست/استفاده نشود، داده‌ای ساخته نشود، اطلاعات ناقص مشکوک نیست، درخواست‌های ردشده بازپرداخت تکمیل‌شده نیستند، تحلیل‌گر تصمیم‌گیر نهایی نیست، هرگز بازپرداخت را تأیید/رد نمی‌کند و فقط از `RISK_TOOLS` استفاده می‌کند. پیام کاربری اولیهٔ عامل ریسک خلاصهٔ پرونده و درخواست تحلیل پروفایل ریسک مشتری احراز هویت‌شده با داده‌های تأییدشدهٔ پایگاه داده را دارد.

## سازوکار فراخوانی ابزار

### حلقهٔ عامل پشتیبانی

تابع `run_support_agent` حلقهٔ `for round_number in range(1, MAX_SUPPORT_TOOL_ROUNDS + 1)` را اجرا می‌کند. هر دور:

1. `support_model_request` را با شمارهٔ دور، مدل و `[system_message, *conversation_messages]` ثبت می‌کند.
2. دستور `chat(model=MODEL_NAME, messages=[system_message, *conversation_messages], tools=SUPPORT_TOOLS)` را اجرا می‌کند.
3. در صورت استثنا: `support_model_error`، لاگ استثنا و گزارش جایگزین نهایی را ثبت و متن زیر را برمی‌گرداند:
   `"I'm sorry, but I couldn't process your request right now. Please try again shortly."`
4. `support_model_response` را با محتوا و داده‌های فراخوانی ابزار ثبت می‌کند.
5. اگر tool_call نبود: `assistant_message.content` یا جایگزین `"I'm sorry, but I couldn't generate a response. Could you please try again?"` را انتخاب می‌کند؛ `AgentLogEventType.FINAL` و `support_agent_completed` را ثبت و متن را برمی‌گرداند.
6. پیام `assistant_message` را به `conversation_messages` می‌افزاید.
7. برای هر tool call:
   - مقدار `tool_name = tool_call.function.name` و `tool_input = tool_call.function.arguments or {}` را می‌خواند.
   - `tool_call_started` را با `TOOL_CALL` و عامل `"Mira"` ثبت می‌کند.
   - اگر نام در `allowed_tools` (پنج نام ابزار پشتیبانی) نباشد، بدون اجرا نتیجه را `{"success": False, "error": f"Unknown tool: {tool_name}"}` قرار می‌دهد.
   - در غیر این صورت `execute_tool(tool_name=..., tool_input=..., user=user, order=order, conversation_messages=conversation_messages, conversation=conversation)` را در try/except صدا می‌زند؛ استثناها به `{"success": False, "error": str(error)}` تبدیل و `tool_execution_exception` ثبت می‌شود.
   - `tool_call_completed` (`TOOL_RESULT`) را ثبت و نتیجه را با `append_tool_result` به `conversation_messages` اضافه می‌کند.
8. پس از اتمام ۸ دور بدون پاسخ غیرابزاری، `support_agent_max_rounds_reached` (`max_rounds=8`) و `FINAL` را ثبت و متن زیر را برمی‌گرداند:
   `"I'm sorry, but I couldn't complete your request right now. Please try again shortly."`

قالب پیام نتیجهٔ ابزار:

```python
def append_tool_result(messages, tool_name, result):
    messages.append({
        "role": "tool",
        "tool_name": tool_name,
        "content": serialize_tool_result(result),
    })
```

### حلقهٔ عامل ریسک

تابع `run_risk_agent` مشابه است با `MAX_RISK_TOOL_ROUNDS = 4` و `allowed_tools = {"get_customer_risk_profile"}`:

- رویدادهای `risk_model_request`، `risk_model_response`، `risk_tool_call_started`، `risk_tool_execution_exception`، `risk_tool_call_completed`، `risk_agent_completed` و `risk_agent_max_rounds_reached` را ثبت می‌کند؛ گزارش‌های نهایی با `AgentLogEventType.RISK` ذخیره می‌شوند.
- در خطای مدل: `risk_model_error`، لاگ استثنا و گزارش زیر را ذخیره و برمی‌گرداند:
  `"Risk Level: INSUFFICIENT DATA\nThe risk profile could not be retrieved or analyzed."`
- در محتوای خالی بدون tool call: جایگزین
  `"Risk Level: INSUFFICIENT DATA\nThe risk assessment could not be completed."`
- فراخوانی‌های ابزار با `{"get_customer_risk_profile"}` بررسی می‌شوند؛ ابزار غیرمجاز نتیجهٔ `{"success": False, "error": "Unknown tool: ..."}` می‌گیرد و اجرا نمی‌شود. `execute_tool` فقط با `user=user` و `conversation=conversation` صدا زده می‌شود (بدون `order` و `conversation_messages`).
- پس از ۴ دور بدون متن نهایی: عبارت
  `"Risk Level: INSUFFICIENT DATA\nThe risk assessment reached its execution limit."` را ذخیره و برمی‌گرداند.

### اجرای عامل مدیر

تابع `run_manager_agent(case_summary, user, order, conversation=None)`:

1. `manager_agent_started` را با شناسهٔ مشتری، شناسهٔ سفارش و خلاصهٔ پرونده ثبت می‌کند.
2. مستقیماً `tools.get_order_details(order_id=order.id, user_id=user.id)` را صدا زده و `manager_tool_call_started` / `manager_tool_call_completed` را ثبت می‌کند (نوع رویدادهای `TOOL_CALL`/`TOOL_RESULT` با عامل `"Manager"`).
3. مستقیماً `tools.get_refund_history(user_id=user.id)` را صدا زده و به‌همین شکل ثبت می‌کند.
4. `manager_internal_data_loaded` (`MANAGER`) را با هر دو داده ثبت می‌کند.
5. `run_risk_agent(user=user, case_summary=case_summary, conversation=conversation)` را صدا می‌زند.
6. `manager_messages` را می‌سازد (پرامپت سیستمی + پیام کاربری با داده‌ها) و `manager_model_request` را ثبت می‌کند.
7. `chat(model=MODEL_NAME, messages=manager_messages)` را بدون `tools` صدا می‌زند.
8. `response.message.content` یا جایگزین زیر را به کار می‌برد:
   `"Decision: REQUEST_INTERNAL_INVESTIGATION\n\nThe manager could not generate a decision. Please arrange further review."`
9. تصمیم را با `AgentLogEventType.MANAGER`، رویداد `manager_agent_completed` با `{"decision_report": manager_result}` ثبت و رشتهٔ خام متن را برمی‌گرداند.
10. هر استثنا `manager_agent_error`، لاگ استثنا و پرتاب دوباره را انجام می‌دهد.

چون تصمیم مدیر متن خام است، ShadRAG آن را تجزیه یا به‌صورت برنامه‌ای اجبار نمی‌کند، `RefoundRequest.status` را به‌روزرسانی نمی‌کند و گزارش مدیر را مستقیماً به مشتری نمی‌فرستد؛ نتیجه به‌عنوان خروجی ابزار `escalate_to_manager` به Mira برمی‌گردد.

### توابع کمکی اعتبارسنجی ارجاع

- `normalize_text(value)`: مقدار `str(value or "").lower().strip()` و سپس `re.sub(r"\s+", " ", value)`.
- `is_explicit_manager_request(messages)`: هر پیام با `message.get("role") == "user"` را بررسی می‌کند؛ محتوا را نرمال می‌کند؛ اگر هر الگو/زیررشتهٔ زیر تطابق یابد `True` می‌دهد: `\bmanager\b`، `\bsupervisor\b`، `\bhuman support\b`، `\bhuman agent\b`، `\breal person\b`، `\bspeak to a person\b`، `\btalk to a person\b`، `\bspeak with someone\b`، `\btalk to someone\b`، `\bmanager please\b`، `\bcall your manager\b`، `مدیر`، `سرپرست`، `اپراتور انسانی`، `پشتیبان انسانی` و `مسئول پشتیبانی`. کل فهرست `conversation_messages` از جمله نوبت‌های قدیمی‌تر بررسی می‌شود؛ بنابراین درخواست قبلی مدیر می‌تواند بررسی ارجاع‌های بعدی در همان حلقه/تاریخچه را برآورده کند.
- `get_customer_messages(messages)`: محتوای نرمال‌شدهٔ پیام‌های `role == "user"` با محتوای غیرخالی.
- `has_customer_provided_refund_reason(messages, claimed_reason)`:
  - اگر `claimed_reason` خالی باشد `False`؛ طول نرمال‌شده کمتر از ۵ → `False`.
  - اگر دلیل نرمال‌شده شامل هر مورد عمومی فهرست ثابت باشد (فهرست دقیق در [ابزارها](tools.md) و کد) با بررسی زیررشته `False` می‌دهد.
  - تنها اگر دلیل نرمال‌شدهٔ ادعایی زیررشتهٔ حداقل یکی از پیام‌های نرمال‌شدهٔ مشتری باشد `True` می‌دهد.

تابع `execute_tool` برای `escalate_to_manager` نیازمند `order is not None` و `conversation_messages is not None` است؛ در غیر این صورت `ValueError` می‌اندازد. اگر اعتبارسنجی شکست بخورد، مقدار زیر را برمی‌گرداند:

```json
{
  "success": false,
  "escalation_blocked": true,
  "reason": "CUSTOMER_REFUND_REASON_REQUIRED",
  "message": "Manager escalation was blocked because the customer has not provided a specific refund reason. Ask the customer why they want a refund. Do not call the manager again until the customer provides a specific reason."
}
```

مقدار `customer_reason` اعتبارسنجی می‌شود اما فقط `case_summary` به `run_manager_agent` می‌رسد.

**ملاحظهٔ تأییدنشده در زمان اجرا**: فهرست `conversation_messages` شامل دیکشنری‌های ساده به‌علاوهٔ شیء `Message` مربوط به Ollama است که برای tool_call دستیار افزوده می‌شود. توابع اعتبارسنجی روی هر عضو `.get("role")` را صدا می‌زنند. در این محیط بررسی بستهٔ `ollama` نصب نبود؛ بنابراین اگر نسخهٔ نصب‌شدهٔ `ollama` از `.get` در `Message` پشتیبانی نکند، اعتبارسنجی ارجاع ممکن است با فهرست ترکیبی استثنا بدهد که حلقهٔ پشتیبانی آن را به‌عنوان خطای ابزار می‌گیرد. این نقطهٔ یکپارچگی را با نسخهٔ واقعی نصب‌شدهٔ `ollama` آزمایش کنید.

## یکپارچگی RAG در عامل

Mira دانش‌نامه را فقط از طریق ابزار `search_knowledge_base` می‌بیند:

1. پرامپت به Mira می‌گوید پیش از پاسخ به پرسش‌های سیاست/گارانتی/شرایط بازپرداخت/سؤالات متداول محصول، `search_knowledge_base` را صدا بزند.
2. `execute_tool` به `tools.rag_knowledge(tool_input["query"])` → `{"result": search_knowledge_base(query)}` در `support/rag.py` توزیع می‌کند.
3. `search_knowledge_base` مجموعهٔ `shadrag` در ChromaDB را با `n_results=3` پرس‌وجو می‌کند و قطعات برتر را با `"\n\n"` به هم می‌چسباند یا `"No relevant information found in company documents."` را برمی‌گرداند.
4. نتیجهٔ ابزار سریال و به‌صورت پیام `role: "tool"` اضافه می‌شود؛ دور بعدی Ollama آن را به‌عنوان زمینه دریافت و پاسخ نهایی را می‌سازد.

قطعات بازیابی‌شده ارجاع یا فرادادهٔ منبع ندارند؛ Mira فقط از خروجی ابزار نمی‌تواند بفهمد قطعه از کدام PDF/صفحه آمده است (شناسه/فایل مبدأ برگردانده نمی‌شود). فایل فعلی `warranty_policy.pdf` به‌جای قواعد پوشش گارانتی متن سیاست بازپرداخت دارد؛ مدل موظف است به اسناد بازیابی‌شده تکیه و در نبود اطلاعات اعلام کند، بنابراین پاسخ پرسش‌های گارانتی ممکن است ناقص/بر پایهٔ سیاست بازپرداخت باشد تا زمانی که فایل اصلاح و دوباره وارد شود. [RAG](rag.md) را ببینید.

## خلاصهٔ مدیریت زمینه

- **زمینهٔ سیستمی**: پرامپت ثابت + شناسهٔ `user.id` + فیلدهای سفارش فعلی (برای Mira)؛ پرامپت ثابت + شناسهٔ مشتری + قواعد (برای ریسک)؛ پرامپت ثابت + داده‌ها/پرونده/گزارش ریسک (برای مدیر).
- **زمینهٔ گفتگو**: همهٔ ردیف‌های `Message` ذخیره‌شدهٔ گفتگو بدون کران؛ رونوشت ابزار فقط در طول درخواست فعلی.
- **زمینهٔ ابزار**: هر نتیجهٔ ابزار به‌صورت JSON در پیام tool در فهرست پیام‌های محلی مدل سریال می‌شود؛ حلقهٔ پشتیبانی/ریسک حداکثر ۸/۴ دور دارد.
- **ماندگاری بین درخواست‌ها**: فقط ردیف‌های `Message` کاربر/دستیار و `AgentLog` باقی می‌مانند؛ حافظهٔ عامل/وضعیت گفتگو، حافظهٔ برداری یا خلاصه‌سازی وجود ندارد.
- **محدودسازی امنیتی**: ابزارها بر اساس `user.id` ارائه‌شده توسط سرور فیلتر می‌کنند؛ مجموعه‌های مجاز نام ابزارهای خارج از طرح‌وارهٔ هر عامل را رد می‌کنند. پاک‌سازی جداگانهٔ prompt-injection یا فیلتر محتوای خروجی در کد وجود ندارد؛ پرامپت‌ها فقط شامل قواعد رفتاری هستند.

## توالی پیام کاربر تا پاسخ هوش مصنوعی

```mermaid
sequenceDiagram
    autonumber
    participant U as مرورگر کاربر
    participant V as support.views.chat
    participant DB as SQLite با ORM جنگو
    participant A as run_support_agent
    participant O as Ollama مدل gemma4:e2b
    participant EX as execute_tool
    participant T as support.tools
    participant R as support.rag
    participant C as مجموعهٔ shadrag در ChromaDB

    U->>V: POST /support/chat/order_id/ با message و CSRF
    V->>DB: get_object_or_404 سفارش با id و user=request.user
    V->>DB: get_or_create گفتگو با user و order
    V->>DB: ساخت Message با role=user
    V->>A: run_support_agent با user و order و conversation
    A->>DB: خواندن پیام‌های گفتگو بر اساس created_at
    A->>DB: AgentLog SUPPORT برای شروع و بارگذاری زمینه
    loop دورهای 1 تا 8
        A->>O: chat با model و messages و SUPPORT_TOOLS
        O-->>A: پیام با content و tool_calls
        alt بدون tool_call
            A->>DB: AgentLog FINAL و support_agent_completed
            A-->>V: رشتهٔ پاسخ نهایی
        else وجود tool_call
            A->>A: افزودن شیء Message دستیار به پیام‌های محلی
            loop هر tool call
                A->>A: بررسی allowed_tools
                A->>EX: execute_tool با نام و ورودی و user و order و messages و conversation
                alt search_knowledge_base
                    EX->>R: rag_knowledge با query
                    R->>C: collection.query با n_results=3
                    C-->>R: documents
                    R-->>EX: متن نتیجه
                else escalate_to_manager مجاز
                    EX->>EX: اعتبارسنجی درخواست مدیر یا دلیل بازپرداخت
                    Note over EX: عامل مدیر و ریسک حلقه‌های تودرتوی Ollama را اجرا می‌کنند
                    EX-->>EX: رشتهٔ گزارش مدیر
                else ابزارهای داده‌ای
                    EX->>T: تابع سفارش/بازپرداخت/تحویل/ریسک با user_id
                    T->>DB: پرس‌وجوی ORM
                    DB-->>T: ردیف‌ها
                    T-->>EX: دیکشنری نتیجه
                end
                EX-->>A: نتیجه یا دیکشنری خطا
                A->>DB: AgentLog TOOL_CALL و TOOL_RESULT
                A->>A: افزودن پیام role=tool با نتیجهٔ سریال‌شده
            end
        end
    end
    A-->>V: متن جایگزین سقف دورها
    V->>DB: ساخت Message با role=assistant و content=reply
    V-->>U: HTTP 200 با JSON شامل reply
```

## توالی ارجاع به مدیر و تحلیل ریسک

```mermaid
sequenceDiagram
    autonumber
    participant M as Mira در run_support_agent
    participant EX as execute_tool
    participant MA as run_manager_agent
    participant DB as ORM SQLite
    participant RA as run_risk_agent
    participant O as Ollama مدل gemma4:e2b
    participant L as AgentLog

    M->>EX: execute_tool برای escalate_to_manager با case_summary و customer_reason
    EX->>EX: اعتبارسنجی درخواست صریح مدیر یا دلیل بازپرداخت
    alt اعتبارسنجی ناموفق
        EX-->>M: نتیجهٔ مسدودشده با CUSTOMER_REFUND_REASON_REQUIRED
    else اعتبارسنجی موفق
        EX->>MA: run_manager_agent با case_summary و user و order و conversation
        MA->>L: AgentLog MANAGER با manager_agent_started
        MA->>DB: tools.get_order_details با order.id و user.id
        MA->>L: AgentLog TOOL_CALL و TOOL_RESULT
        MA->>DB: tools.get_refund_history با user.id
        MA->>L: AgentLog TOOL_CALL و TOOL_RESULT و manager_internal_data_loaded
        MA->>RA: run_risk_agent با user و case_summary و conversation
        loop دورهای 1 تا 4
            RA->>O: chat با RISK_TOOLS
            O-->>RA: tool_call برای get_customer_risk_profile یا متن
            RA->>DB: get_customer_risk_profile با user.id
            RA->>L: AgentLog RISK و TOOL_CALL و TOOL_RESULT
        end
        RA-->>MA: متن گزارش ریسک
        MA->>O: chat با MANAGER_SYSTEM_PROMPT و سفارش و بازپرداخت و ریسک و خلاصهٔ پرونده
        O-->>MA: متن گزارش تصمیم مدیر
        MA->>L: AgentLog MANAGER با تصمیم و completed
        MA-->>EX: رشتهٔ گزارش مدیر
        EX-->>M: گزارش مدیر به‌عنوان نتیجهٔ ابزار
        M->>M: افزودن نتیجهٔ ابزار و ادامهٔ حلقهٔ پشتیبانی
    end
```

## حالت‌های خطا

| سناریو | رفتار واقعی کد |
|---|---|
| سرویس Ollama خاموش/خطای اتصال/مدل غایب در فراخوانی Mira | در همان دور گرفته می‌شود؛ `support_model_error` و استثنا ثبت و متن عذرخواهی ثابت `"I'm sorry, but I couldn't process your request right now. Please try again shortly."` برگردانده می‌شود؛ `views.chat` آن را به‌عنوان پیام دستیار ذخیره و HTTP 200 JSON برمی‌گرداند. |
| Mira محتوایی برنگرداند و tool_call نداشته باشد | جایگزین ثابت `"I'm sorry, but I couldn't generate a response. Could you please try again?"`؛ ثبت با `FINAL`. |
| Mira از ۸ دور ابزار عبور کند | `support_agent_max_rounds_reached` ثبت؛ `"I'm sorry, but I couldn't complete your request right now. Please try again shortly."` برگردانده و به‌عنوان پیام دستیار ذخیره می‌شود. |
| مدل نام ابزاری خارج از مجموعهٔ مجاز برگرداند | اجرا نمی‌شود؛ `{"success": False, "error": "Unknown tool: <name>"}` ثبت و به‌عنوان نتیجهٔ ابزار اضافه می‌شود؛ مدل یک دور دیگر می‌گیرد. |
| ابزار استثنا بدهد (کلید غایب، مقدار نامعتبر، خطای DB، خطای Chroma، خطای مدیر) | در حلقهٔ ابزار پشتیبانی/ریسک گرفته می‌شود؛ نتیجه `{"success": False, "error": str(error)}`؛ استثنا ثبت (`tool_execution_exception` / `risk_tool_execution_exception`); حلقه ادامه می‌یابد. |
| شکست اعتبارسنجی ارجاع | دیکشنری مسدودشده با `escalation_blocked: True` و کد دلیل برگردانده می‌شود؛ عامل مدیر اجرا نمی‌شود. |
| خطای مدل در عامل ریسک | عامل ریسک می‌گیرد، `risk_model_error` ثبت می‌کند و گزارش `"Risk Level: INSUFFICIENT DATA\nThe risk profile could not be retrieved or analyzed."` را ذخیره/برمی‌گرداند؛ مدیر با همین گزارش ادامه می‌دهد. |
| عامل ریسک بدون محتوا/ابزار برگردد | جایگزین `"Risk Level: INSUFFICIENT DATA\nThe risk assessment could not be completed."` به‌عنوان گزارش `RISK` ذخیره و به مدیر داده می‌شود. |
| عامل ریسک از ۴ دور عبور کند | گزارش `"Risk Level: INSUFFICIENT DATA\nThe risk assessment reached its execution limit."` ذخیره می‌شود. |
| خطای مدل/اجرای مدیر | `manager_agent_error` ثبت و استثنا دوباره پرتاب می‌شود؛ حلقهٔ پشتیبانی Mira آن را به‌عنوان خطای اجرای ابزار می‌گیرد و نتیجهٔ خطای ابزار به Mira می‌فرستد؛ Mira می‌تواند به مشتری پاسخ دهد. |
| محتوای خالی مدیر | جایگزین `"Decision: REQUEST_INTERNAL_INVESTIGATION\n\nThe manager could not generate a decision. Please arrange further review."`؛ ثبت و به Mira برگردانده می‌شود. |
| خطای نوشتن گزارش | `log_agent_event` استثنا را می‌گیرد، در لاگ پایتون ثبت و `None` برمی‌گرداند؛ جریان پشتیبانی قطع نمی‌شود. |
| خطای import/مقداردهی ChromaDB در `support.rag` | استثنا در import زنجیرهٔ `support.rag` → `support.tools` → `support.agents` → `support.views` → URLconf منتشر می‌شود؛ بارگذاری URL/راه‌اندازی سرور Django خطا می‌دهد نه مدیریت در هر گفتگو. [عیب‌یابی](troubleshooting.md) را ببینید. |
| استثنای پیش‌بینی‌نشدهٔ `views.chat` بیرون حلقه (مثلاً خطای DB در ذخیرهٔ پیام، جستجوی گفتگوی تکراری) | try/except در نما نیست؛ پیام کاربر ممکن است قبلاً ذخیره شده باشد؛ درخواست خطای سرور برمی‌گرداند و برای آن فراخوانی ناموفق پیام دستیار ذخیره نمی‌شود. |
| درخواست ناشناس یا GET به `/support/chat/<id>/` | تزئین‌گر ورود/POST وجود ندارد: جستجوی سفارش با `AnonymousUser` خطا می‌دهد؛ GET مقدار `None` از نما برمی‌گرداند (Django برای نبود HttpResponse خطا می‌دهد). این رفتار API عمومی موردنظر نیست. |
| شیء Ollama `Message` در `conversation_messages` و استفاده از `.get("role")` در اعتبارسنجی ارجاع | در این محیط در زمان اجرا تأیید نشده؛ بسته به پیاده‌سازی کتابخانهٔ ollama احتمال `AttributeError` وجود دارد (ملاحظهٔ بالا). |

## مستندات مرتبط

- [ابزارها](tools.md) برای طرح‌واره/نتیجه/خطای دقیق ابزارها.
- [RAG](rag.md) برای دانش‌نامه و ChromaDB.
- [معماری](architecture.md) برای نمودارهای درخواست/پاسخ.
- [پایگاه داده](database.md) برای ماندگاری `Conversation`، `Message` و `AgentLog`.
