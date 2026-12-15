# معماری

این سند معماری واقعی پیاده‌سازی‌شده در کد ShadRAG را شرح می‌دهد: چیدمان پروژهٔ Django، چرخهٔ درخواست/پاسخ، احراز هویت، بازیابی سفارش، گردش کار سه‌عاملی هوش مصنوعی، اجرای ابزارها، بازیابی RAG از ChromaDB و ارتباط با Ollama.

## نمای کلی معماری

ShadRAG یک برنامهٔ Django با رندر سمت سرور است که سه لایهٔ همکار دارد:

1. **لایهٔ وب و احراز هویت**: نماها، مسیرها، قالب‌ها، `LoginView`/`LogoutView`، صفحات سفارش محافظت‌شده با ورود، داشبورد پشتیبانی ویژهٔ staff و بخش مدیریت استاندارد Django.
2. **لایهٔ هماهنگی هوش مصنوعی**: فایل `support/agents.py` عامل پشتیبانی مشتری («Mira»)، عامل مدیر و عامل تحلیل‌گر ریسک را تعریف می‌کند؛ این لایه Ollama را صدا می‌زند و فراخوانی ابزارها را از طریق `support/agents.py:execute_tool` توزیع می‌کند.
3. **لایهٔ داده و دانش**:
   - **داده‌های رابطه‌ای** در SQLite از طریق ORM جنگو: مدل‌های `Product`، `Order`، `RefoundRequest`، `Tracking`، `Conversation`، `Message`، `AgentLog` به‌همراه جدول‌های احراز هویت/مدیریت/نشست Django.
   - **دانش برداری** در ChromaDB: مجموعهٔ `shadrag` در مسیر `./chromadb` که از PDFهای `docs/policy/` ساخته شده و توسط `support/rag.py:search_knowledge_base` پرس‌وجو می‌شود و از طریق `support/tools.py:rag_knowledge` در اختیار عامل قرار می‌گیرد.

```mermaid
flowchart TB
    UI["مرورگر: قالب‌های Django و JavaScript ساده"]
    subgraph Core["پروژهٔ Django (core)"]
        URLs["core/urls.py"]
        Auth["احراز هویت Django: LoginView و LogoutView"]
        Orders["orders.views و orders.admin"]
        Support["support.views و support.admin"]
        Agents["support.agents"]
        Tools["support.tools"]
        Rag["support.rag"]
        Admin["بخش مدیریت Django"]
    end
    DB[("SQLite3: db.sqlite3")]
    Chroma[("ChromaDB: ./chromadb مجموعهٔ shadrag")]
    PDFs["docs/policy: product_faq.pdf و refund_policy.pdf و warranty_policy.pdf"]
    LLM["سرویس محلی Ollama: gemma4:e2b"]

    UI -->|"درخواست HTTP GET/POST"| URLs
    URLs --> Auth
    URLs --> Orders
    URLs --> Support
    URLs --> Admin
    Orders --> DB
    Support --> DB
    Support --> Agents
    Agents -->|"فراخوانی ollama.chat()"| LLM
    Agents --> Tools
    Tools --> DB
    Tools --> Rag
    Rag --> Chroma
    Rag -.->|"ورود دستی با load_documents()"| PDFs
```

### ساختار پروژهٔ Django

- **بستهٔ پروژه**: `core/` شامل `settings.py`، `urls.py`، `asgi.py` و `wsgi.py`.
- **اپ‌های محلی نصب‌شده**: `orders` و `support` در کنار اپ‌های استاندارد Django شامل `admin`، `auth`، `contenttypes`، `sessions`، `messages` و `staticfiles`.
- **پایگاه داده**: `django.db.backends.sqlite3` در `BASE_DIR / "db.sqlite3"`.
- **قالب‌ها**: `TEMPLATES[0]["DIRS"] = ['templates']` (مسیر نسبی به پوشهٔ کاری) و `APP_DIRS=True`.
- **احراز هویت**: نشست Django؛ `LOGIN_URL='/login/'`، `LOGIN_REDIRECT_URL='/orders/'` و `LOGOUT_REDIRECT_URL='/login/'`.
- **مسیرهای ریشه** در `core/urls.py`:

| مسیر | پردازشگر | نام | رفتار دسترسی |
|---|---|---|---|
| `/` | `TemplateView(template_name="home/index.html")` | `index` | عمومی |
| `/admin/` | `admin.site.urls` | — | بخش مدیریت Django برای staff/ابرمدیر |
| `/login/` | `auth_views.LoginView(template_name="accounts/login.html")` | `login` | عمومی |
| `/logout/` | `auth_views.LogoutView()` | `logout` | فقط POST؛ نمای خروج Django |
| `/orders/` | `include("orders.urls")` | — | شامل نماهای محافظت‌شده با ورود |
| `/support/` | `include("support.urls")` | — | POST گفتگو و مسیرهای داشبورد کارکنان |

- **مسیرهای اپ سفارش‌ها** (`orders/urls.py`): `/orders/` → `orders_list` (`login_required`، نام `orders_list`)؛ `/orders/<int:order_id>/` → `orders_detail` (`login_required`، نام `order_detail`).
- **مسیرهای اپ پشتیبانی** (`support/urls.py`): `/support/chat/<int:order_id>/` → `views.chat` (بدون نام در URL و بدون تزئین‌گر ورود)؛ `/support/dashboard/` → `views.dashboard` (`@staff_member_required`، نام `dashboard`)؛ `/support/dashboard/<int:conversation_id>/` → `views.conversation_detail` (`@staff_member_required`، نام `conversation_detail`).

## چرخهٔ درخواست و پاسخ

صفحات معمولی از الگوی Django پیروی می‌کنند: مسیر حل می‌شود، نما اجرا می‌شود، ORM یا قالب پاسخ HTML می‌دهد. هیچ لایهٔ REST Framework یا API جداگانه‌ای وجود ندارد. تنها نقطهٔ پایانی JSON نمای گفتگو است:

- `POST /support/chat/<order_id>/` با بدنهٔ JSON مانند `{"message": "..."}` و توکن CSRF.
- در صورت نبودن/خالی‌بودن پیام: پاسخ HTTP 400 با JSON `{"error": "empty message"}`.
- در موفقیت: پاسخ HTTP 200 با JSON `{"reply": "..."}`.

اجرای گفتگو همگام است: اتصال HTTP تا پایان فراخوانی `run_support_agent`، حلقه‌های Ollama و ابزارها باز می‌ماند. مرورگر پس از حدود یک ثانیه نشانگر تایپ را نمایش می‌دهد و ورودی را تا رسیدن پاسخ JSON غیرفعال می‌کند.

هنگام بارگذاری پیکربندی مسیرهای Django، فایل `core/urls.py` ماژول `support.urls` را import می‌کند که به `support.views`، `support.agents`، `support.tools` و `support.rag` می‌رسد. import شدن `support.rag` بلافاصله `PersistentClient` مربوط به ChromaDB را در `./chromadb` ایجاد/باز می‌کند و مجموعهٔ `shadrag` را می‌گیرد یا می‌سازد. این عارضهٔ جانبیِ زمان import یعنی راه‌اندازی ChromaDB هنگام شروع سرور/بارگذاری URL رخ می‌دهد، نه به‌صورت تنبل در اولین درخواست گفتگو.

## جریان احراز هویت و ناوبری

```mermaid
flowchart TD
    Home["GET / صفحهٔ عمومی خانه TemplateView"]
    LoginPage["GET /login/ نمای LoginView با قالب accounts/login.html"]
    LoginPost["POST /login/ با نام کاربری و رمز"]
    Orders["GET /orders/ نمای orders_list با login_required"]
    Detail["GET /orders/<order_id>/ نمای orders_detail با login_required"]
    ChatUI["پنل گفتگو در order_detail.html"]
    ChatPost["POST /support/chat/<order_id>/ نمای support.views.chat"]
    StaffCheck{"بررسی staff_member_required"}
    Dashboard["GET /support/dashboard/ فقط staff"]
    Conversation["GET /support/dashboard/<conversation_id>/ فقط staff"]
    Admin["GET /admin/ بخش مدیریت Django"]
    Logout["POST /logout/ نمای LogoutView"]

    Home --> LoginPage
    LoginPage --> LoginPost
    LoginPost -->|"ورود موفق"| Orders
    LoginPost -->|"ورود ناموفق"| LoginPage
    LoginPost -->|"ممکن است به next هدایت شود"| Detail
    Orders --> Detail
    Detail --> ChatUI
    ChatUI --> ChatPost
    Home -->|"پیوند ورود"| LoginPage
    Home -->|"کارت سفارش‌ها"| Orders
    Home -->|"کارت داشبورد پشتیبانی"| StaffCheck
    Orders --> Logout
    Detail --> Logout
    StaffCheck -->|"کاربر staff است"| Dashboard
    StaffCheck -->|"کاربر staff نیست"| LoginPage
    Dashboard --> Conversation
    Home -->|"پیوند مدیریت"| Admin
    Logout --> LoginPage
```

جزئیات کلیدی:

- قالب `accounts/login.html` نام کاربری و رمز را همراه `{% csrf_token %}` و مقدار پنهان `next` ارسال می‌کند؛ فرم پیش‌فرض `AuthenticationForm` جنگو اعتبارسنجی و نمایش خطا را انجام می‌دهد.
- ورود موفق بدون پارامتر `next` به `LOGIN_REDIRECT_URL = "/orders/"` هدایت می‌شود.
- نماهای `orders_list` و `orders_detail` با `@login_required` محافظت می‌شوند و کاربران ناشناس را به `/login/?next=...` هدایت می‌کنند.
- پیوند «Support Dashboard» در صفحهٔ اصلی به `{% url 'dashboard' %}` (`/support/dashboard/`) اشاره دارد که با `@staff_member_required` محافظت می‌شود؛ کاربران واردشدهٔ غیرstaff توسط این تزئین‌گر هدایت می‌شوند.
- گفتگو در صفحهٔ جزئیات سفارش پس از ورود در دسترس است. اولین تعامل گفتگو با `Conversation.objects.get_or_create(user=request.user, order=order)` یک `Conversation` می‌سازد؛ صفحهٔ جداگانه‌ای برای «گفتگوی جدید» وجود ندارد.
- نمای `support.views.chat` فاقد `@login_required` و `@require_POST` است. هرچند پرس‌وجوی سفارش با `get_object_or_404(Order, id=order_id, user=request.user)` محدود شده، فراخوانی ناشناس نمی‌تواند با `AnonymousUser` این جستجو را برآورده کند و به‌جای هدایت تمیز، خطای سرور ایجاد می‌شود؛ درخواست GET نیز پاسخی برنمی‌گرداند. [سفارش‌ها](orders.md) و [عیب‌یابی](troubleshooting.md) را ببینید.

## جریان بازیابی سفارش

### صفحات مشتری

- `orders.views.orders_list`: `Order.objects.filter(user=request.user)` → قالب `orders/order_list.html`.
- `orders.views.orders_detail(request, order_id)`:
  - `order = get_object_or_404(Order, id=order_id)` — **به `request.user` محدود نشده است**.
  - `refunds = RefoundRequest.objects.filter(order=order)`.
  - `conversation = Conversation.objects.get(user=user, order=order)`؛ فقط `Conversation.DoesNotExist` را می‌گیرد و در غیر این صورت `conversation=None` و `previous_messages=[]` قرار می‌دهد.
  - در صورت وجود گفتگو: `previous_messages = conversation.messages.order_by("created_at")`.
  - قالب `orders/order_detail.html` با مقادیر `order`، `refunds`، `conversation` و `previous_messages` رندر می‌شود.

چون `orders_detail` سفارش را بر اساس کاربر واردشده محدود نمی‌کند، هر کاربر واردشده‌ای که شناسهٔ سفارش را بداند یا حدس بزند می‌تواند جزئیات آن سفارش و درخواست‌های بازپرداختش را ببیند. نمای گفتگو سفارش را به `request.user` محدود می‌کند و جستجوی پیام‌های قبلی در قالب بر اساس `user` و `order` فیلتر می‌شود. این یک محدودیت کنترل دسترسی پیاده‌سازی است، نه قابلیت موردنظر.

### توالی استعلام سفارش از طریق عامل هوش مصنوعی

```mermaid
sequenceDiagram
    autonumber
    participant U as مرورگر مشتری
    participant OV as orders.views.orders_detail
    participant DB as SQLite با ORM جنگو
    participant JS as JavaScript قالب order_detail.html
    participant CV as support.views.chat
    participant AG as run_support_agent
    participant TL as tools.get_order_details
    participant OL as Ollama مدل gemma4:e2b

    U->>OV: GET /orders/order_id/
    OV->>DB: get_object_or_404 سفارش با id=order_id
    OV->>DB: RefoundRequest.objects.filter با order=order
    OV->>DB: Conversation.objects.get با user و order
    OV-->>U: رندر order_detail.html با سفارش و بازپرداخت‌ها و پیام‌های قبلی
    U->>JS: باز کردن پنل گفتگو و ارسال سؤال دربارهٔ سفارش
    JS->>CV: POST /support/chat/order_id/ با JSON و توکن CSRF
    CV->>DB: get_object_or_404 سفارش با id و user=request.user
    CV->>DB: get_or_create گفتگو با user و order
    CV->>DB: ساخت Message با role=user
    CV->>AG: run_support_agent با user و order و conversation
    AG->>DB: خواندن پیام‌های گفتگو به ترتیب created_at
    AG->>OL: chat با model=gemma4:e2b و messages و SUPPORT_TOOLS
    OL-->>AG: tool_call به نام get_order_details با order_id
    AG->>TL: tools.get_order_details با order_id و user_id
    TL->>DB: Order.objects.get با id=order_id و user_id=user_id
    DB-->>TL: ردیف سفارش
    TL-->>AG: success true و فیلدهای سفارش
    AG->>DB: ثبت AgentLog با TOOL_CALL و TOOL_RESULT
    AG->>OL: chat با افزودن نتیجهٔ ابزار
    OL-->>AG: متن نهایی دستیار
    AG->>DB: ثبت AgentLog با FINAL
    AG-->>CV: متن پاسخ نهایی
    CV->>DB: ساخت Message با role=assistant و content=reply
    CV-->>JS: پاسخ JSON با کلید reply
    JS-->>U: افزودن حباب پاسخ دستیار به گفتگو
```

## چرخهٔ حیات گفتگوی هوش مصنوعی

1. **ذخیرهٔ پیام کاربر**: `support.views.chat` بدنهٔ JSON را تجزیه می‌کند، `message` را اعتبارسنجی می‌کند، سفارش را با `id` و `request.user` می‌یابد، گفتگوی `(user, order)` را می‌گیرد یا می‌سازد و `Message(role="user")` را ذخیره می‌کند.
2. **فراخوانی عامل**: تابع `run_support_agent(user, order, conversation)` به‌صورت همگام اجرا می‌شود.
3. **بارگذاری زمینه**: عامل گفتگو را بر اساس شناسه دوباره بارگذاری می‌کند و همهٔ رکوردهای `Message` آن را به ترتیب `created_at` می‌خواند. در `Message` فقط نقش‌های `user` و `assistant` ذخیره می‌شوند؛ فراخوانی‌ها و نتایج ابزار در `Message` ذخیره نمی‌شوند.
4. **زمینهٔ سیستمی**: پیام سیستمی ترکیبی از `SUPPORT_SYSTEM_PROMPT` ثابت و بخش پویا شامل شناسهٔ مشتری واردشده و اطلاعات سفارش فعلی (شناسه، نام محصول، وضعیت نمایشی، مبلغ و شمارهٔ رهگیری) است.
5. **حلقهٔ ابزار**: حداکثر `MAX_SUPPORT_TOOL_ROUNDS = 8` دور فراخوانی `ollama.chat(model=MODEL_NAME, messages=[system_message, *conversation_messages], tools=SUPPORT_TOOLS)`. اگر دستیار `tool_calls` برگرداند، هر فراخوانی با `allowed_tools` بررسی، از طریق `execute_tool` اجرا، در `AgentLog` ثبت و به‌صورت پیام `{"role": "tool", "tool_name": ..., "content": json_string}` افزوده می‌شود. پیام tool_call خود دستیار نیز به‌صورت شیء `Message` برگشتی Ollama اضافه می‌شود. حلقه تا دریافت پاسخ متنی نهایی یا رسیدن به سقف دورها ادامه می‌یابد.
6. **ذخیرهٔ نهایی**: `support.views.chat` پاسخ برگشتی را به‌عنوان `Message(role="assistant")` ذخیره و با `JsonResponse({"reply": reply})` پاسخ می‌دهد. اگر مدل/حلقه متن جایگزین (fallback) برگرداند، همان متن نیز به‌عنوان پیام دستیار ذخیره می‌شود.
7. **بازبینی کارکنان**: رکوردهای `AgentLog` درخواست‌ها/پاسخ‌های پشتیبانی، فراخوانی/نتیجهٔ ابزارها، فعالیت مدیر و ریسک و پاسخ نهایی را ثبت می‌کنند. کارکنان می‌توانند آن‌ها را در `/support/dashboard/<conversation_id>/` و بخش مدیریت ببینند. این گزارش‌ها شامل داده‌های سریال‌شدهٔ پیام‌ها/درخواست مدل هستند و ممکن است محتوای مکالمه را در بر بگیرند.

```mermaid
sequenceDiagram
    autonumber
    participant B as مرورگر
    participant V as support.views.chat
    participant DB as SQLite با ORM جنگو
    participant A as run_support_agent
    participant T as execute_tool
    participant TL as support.tools
    participant R as support.rag
    participant C as مجموعهٔ shadrag در ChromaDB
    participant O as Ollama مدل gemma4:e2b

    B->>V: POST /support/chat/order_id/ با JSON شامل message
    V->>DB: get_object_or_404 سفارش با id و user=request.user
    V->>DB: get_or_create گفتگو برای user و order
    V->>DB: ساخت Message با role=user
    V->>A: run_support_agent با user و order و conversation
    A->>DB: خواندن پیام‌ها بر اساس created_at
    loop حداکثر MAX_SUPPORT_TOOL_ROUNDS برابر 8
        A->>O: chat با model و messages و SUPPORT_TOOLS
        O-->>A: پیام دستیار با یا بدون tool_calls
        alt بدون tool_calls
            A->>DB: AgentLog با FINAL
            A-->>V: متن دستیار یا متن جایگزین
        else وجود tool_calls
            A->>A: افزودن پیام tool_call دستیار به حافظهٔ محلی
            loop اجرای ترتیبی هر tool call
                A->>T: execute_tool با نام و ورودی و user و order و conversation
                alt ابزار search_knowledge_base
                    T->>TL: rag_knowledge با query
                    TL->>R: search_knowledge_base با query
                    R->>C: collection.query با query_texts=[query] و n_results=3
                    C-->>R: documents
                    R-->>T: قطعات برتر پیوسته یا پیام نبود اطلاعات
                else ابزارهای داده‌ای
                    T->>TL: فراخوانی تابع ابزار با user_id
                    TL->>DB: پرس‌وجوی ORM محدود به کاربر
                    DB-->>TL: داده‌های مدل
                    TL-->>T: دیکشنری نتیجه
                end
                T-->>A: نتیجهٔ ابزار
                A->>DB: AgentLog با TOOL_CALL و TOOL_RESULT
                A->>A: افزودن پیام role=tool
            end
        end
    end
    A-->>V: پاسخ نهایی یا متن جایگزین سقف دورها
    V->>DB: ساخت Message با role=assistant
    V-->>B: JSON شامل reply
```

### ارجاع، مدیر و ریسک

ابزار `escalate_to_manager` یکی از ابزارهای پشتیبانی Mira است. اعتبارسنجی در `execute_tool` این شرط‌ها را بررسی می‌کند:

1. آرگومان‌های `order` و `conversation_messages` به `execute_tool` داده شده باشند.
2. یا پیام‌های کاربر صراحتاً درخواست مدیر/انسان کرده باشند (الگوهای `is_explicit_manager_request` به انگلیسی و فارسی)، یا آرگومان `customer_reason` اعتبارسنجی `has_customer_provided_refund_reason` را بگذراند: طول دلیل نرمال‌شده حداقل ۵ کاراکتر، نبود عبارت‌های عمومی از فهرست ثابت و وجود دلیل به‌صورت زیررشته در حداقل یکی از پیام‌های کاربر.

در صورت شکست اعتبارسنجی، `execute_tool` نتیجهٔ مسدودشدهٔ ساخت‌یافته (`success: False`، `escalation_blocked: True`، `reason`، `message`) را به مدل برمی‌گرداند؛ عامل مدیر اجرا نمی‌شود. در صورت موفقیت اعتبارسنجی، `run_manager_agent(case_summary, user, order, conversation)` اجرا می‌شود:

- مستقیماً توابع `tools.get_order_details` و `tools.get_refund_history` را به‌صورت پایتونی (نه از طریق حلقهٔ ابزار پشتیبانی) صدا می‌زند و داده‌ها را ثبت می‌کند.
- تابع `run_risk_agent(user, case_summary, conversation)` را صدا می‌زند.
- عامل ریسک فقط ابزار `get_customer_risk_profile` را در حلقهٔ ابزار مخصوص خود با Ollama (`MAX_RISK_TOOL_ROUNDS = 4`) استفاده می‌کند و یک گزارش متنی ساخت‌یافته برمی‌گرداند.
- سپس عامل مدیر یک‌بار Ollama را با `MANAGER_SYSTEM_PROMPT` و زمینهٔ جمع‌آوری‌شدهٔ پرونده/ریسک و بدون `tools` صدا می‌زند و تصمیمی متنی مانند `APPROVE_REFUND` یا `REQUEST_CUSTOMER_INFORMATION` برمی‌گرداند.
- نتیجهٔ مدیر به‌عنوان `AgentLog` با نوع رویداد `MANAGER` ثبت و به‌عنوان نتیجهٔ ابزار به Mira بازگردانده می‌شود. هیچ کدی تصمیم مدیر را تجزیه نمی‌کند یا `RefoundRequest.status` را تغییر نمی‌دهد؛ اجرای عامل‌ها نسبت به جدول‌های کسب‌وکار سفارش/بازپرداخت/رهگیری فقط خواندنی است و فقط گفتگو، پیام و گزارش عامل نوشته می‌شود.

## چرخهٔ اجرای ابزار

تابع `support/agents.py:execute_tool(tool_name, tool_input, user, order=None, conversation=None, conversation_messages=None)` نقطهٔ توزیع واحد فراخوانی‌های ابزار مدل است:

1. اگر `user is None` باشد، `ValueError("Authenticated customer is required.")` می‌اندازد.
2. بر اساس نام دقیق ابزار توزیع می‌کند:
   - `get_order_details` → `tools.get_order_details(tool_input["order_id"], user.id)`
   - `get_refund_history` → `tools.get_refund_history(user.id)`
   - `check_delivery_status` → `tools.check_delivery_status(tool_input["tracking_number"], user.id)`
   - `search_knowledge_base` → `tools.rag_knowledge(tool_input["query"])`
   - `get_customer_risk_profile` → `tools.get_customer_risk_profile(user.id)`
   - `escalate_to_manager` → اعتبارسنجی و سپس `run_manager_agent(...)`
   - نام ناشناس → `ValueError(f"Unknown tool: {tool_name}")`
3. در `run_support_agent` و `run_risk_agent` ابتدا نام ابزار با مجموعهٔ `allowed_tools` همان عامل بررسی می‌شود. پشتیبانی پنج ابزار حوزه را مجاز می‌داند؛ ریسک فقط `get_customer_risk_profile` را. خطاهای پرتاب‌شده در حین توزیع در حلقهٔ عامل گرفته می‌شوند، به نتیجهٔ ابزار `{"success": False, "error": str(exc)}` تبدیل، ثبت و به مدل برگردانده می‌شوند تا حلقه ادامه یابد.

فراخوانی مستقیم `execute_tool` در برابر نبودن کلیدهای اجباری محافظت خودکار ندارد: توابع آرگومان‌ها را مستقیماً با `tool_input["..."]` می‌خوانند، بنابراین `KeyError`/خطاهای اعتبارسنجی توسط حلقه‌های فراخواننده به‌عنوان نتیجهٔ خطای ابزار مدیریت می‌شوند. همهٔ جستجوهای داده بر اساس `user_id`/`order.user_id` فیلتر می‌شوند؛ در نتیجه عامل نمی‌تواند از طریق این ابزارها سفارش، بازپرداخت، رهگیری یا نمای ریسک مشتری دیگری را بگیرد (با وجود شکاف جداگانهٔ کنترل دسترسی در نمای HTML جزئیات سفارش که در بالا ذکر شد).

## چرخهٔ بازیابی RAG

RAG به دو فاز تقسیم می‌شود: ورود دستی اسناد و بازیابی در زمان اجرا.

**ورود اسناد (`load_documents`، دستی):**

1. مسیر `docs_path = "docs/policy/"` را با `os.listdir` می‌خواند.
2. برای هر فایل `.pdf` یک `pypdf.PdfReader` می‌سازد، متن همهٔ صفحات را با `page.extract_text()` به هم متصل می‌کند و با `chunk_text(raw_text, size=1000)` قطعه‌بندی می‌کند.
3. شناسه‌ها به‌صورت `f"{filename}_{i}"` برای هر قطعه ساخته می‌شوند و `documents` و `ids` به `collection.add(documents=documents, ids=ids)` داده می‌شوند.
4. کد هیچ فراداده‌ای (نام فایل مبدأ، صفحه، دسته) ذخیره نمی‌کند و reset/upsert/مدیریت تکراری ندارد. این تابع هرگز به‌صورت خودکار توسط برنامه فراخوانی نمی‌شود.

**بازیابی در زمان اجرا (`search_knowledge_base`):**

1. در `support/rag.py` تعریف شده و در `support/tools.py` import می‌شود.
2. عامل پشتیبانی ابزار `search_knowledge_base` را از طریق `execute_tool` صدا می‌زند؛ پوشش `tools.rag_knowledge(query)` مقدار `{"result": search_knowledge_base(query)}` را برمی‌گرداند.
3. `rag.search_knowledge_base(query)` روی مجموعهٔ `shadrag` در ChromaDB دستور `collection.query(query_texts=[query], n_results=3)` را اجرا می‌کند.
4. اگر `results["documents"][0]` خالی باشد، رشتهٔ `"No relevant information found in company documents."` را برمی‌گرداند؛ در غیر این صورت قطعات برگشتی را با `"\n\n"` به هم می‌چسباند.
5. رشتهٔ نتیجه به‌صورت JSON در محتوای پیام tool سریال می‌شود و در دور بعدی حلقه به Ollama فرستاده می‌شود. در کد آستانهٔ شباهت، فیلتر فراداده، گزارش امتیاز، ارجاع یا حذف تکراری وجود ندارد.

```mermaid
sequenceDiagram
    autonumber
    participant U as مشتری
    participant AG as عامل پشتیبانی Mira
    participant OL as Ollama مدل gemma4:e2b
    participant T as tools.rag_knowledge
    participant R as rag.search_knowledge_base
    participant C as مجموعهٔ shadrag در ChromaDB

    U->>AG: سؤال دربارهٔ سیاست‌ها یا بازپرداخت یا گارانتی یا پرسش‌های محصول
    AG->>OL: chat با SUPPORT_TOOLS
    OL-->>AG: tool_call به نام search_knowledge_base با query
    AG->>T: execute_tool برای search_knowledge_base با tool_input
    T->>R: search_knowledge_base با query
    R->>C: collection.query با query_texts=[query] و n_results=3
    C-->>R: نتایج شامل documents[0]
    alt فهرست documents خالی است
        R-->>T: No relevant information found in company documents.
    else قطعاتی برگشت داده شد
        R-->>T: سه قطعهٔ برتر پیوسته با دو خط جدید
    end
    T-->>AG: دیکشنری با کلید result شامل متن
    AG->>OL: chat با افزودن نتیجهٔ role=tool
    OL-->>AG: پاسخ نهایی دستیار برای مشتری
    AG-->>U: پاسخ از طریق support.views.chat و ذخیره به‌عنوان Message
```

### جزئیات ذخیره‌سازی ChromaDB تأییدشده از فایل‌های ذخیره‌شده

- کلاینت: `chromadb.PersistentClient(path="./chromadb")`.
- تابع برداری: `DefaultEmbeddingFunction()` از `chromadb.utils.embedding_functions` (تابع پیش‌فرض داخلی ChromaDB؛ نام مدل در کد ShadRAG مشخص نشده است).
- مجموعه: `shadrag` که با `get_or_create_collection(name="shadrag", embedding_function=embedding_fn)` ایجاد/باز می‌شود.
- وضعیت ذخیره‌شدهٔ بررسی‌شده به‌صورت فقط‌خواندنی در فضای کاری:
  - پایگاه دادهٔ SQLite مربوط به Chroma: `chromadb/chroma.sqlite3`.
  - مجموعهٔ `shadrag` با بعد بردار `384`؛ طرح‌وارهٔ ذخیره‌شده تابع برداری پیش‌فرض شناخته‌شده را ثبت کرده و فضای HNSW را `l2` با `ef_construction=100`، `max_neighbors=16`، `ef_search=100` و `batch_size=100` نشان می‌دهد.
  - ۱۲ بردار با شناسه‌های `product_faq.pdf_0` تا `product_faq.pdf_3`، `refund_policy.pdf_0` تا `refund_policy.pdf_3` و `warranty_policy.pdf_0` تا `warranty_policy.pdf_3`.
  - کلید فرادادهٔ ذخیره‌شده فقط `chroma:document` (متن قطعه) است؛ هیچ فیلد فرادادهٔ سفارشی برای منبع/دسته/صفحه وجود ندارد.

## ارتباط با مدل از طریق Ollama

- فایل `support/agents.py` تابع `from ollama import chat` را import می‌کند و `chat(model=MODEL_NAME, messages=..., tools=...)` را بدون میزبان، streaming، دما، seed یا گزینه‌های دیگر صدا می‌زند.
- مقدار `MODEL_NAME = "gemma4:e2b"` مدل برنامه است. عامل مدیر `chat` را بدون `tools` صدا می‌زند؛ حلقه‌های پشتیبانی و ریسک فهرست ابزارهای خود را می‌فرستند.
- کلاینت پایتونی `ollama` میزبان/پورت سفارشی از کد دریافت نمی‌کند و ShadRAG متغیر محیطی‌ای برای پیکربندی Ollama نمی‌خواند؛ رفتار اتصال محلی پیش‌فرض کلاینت نصب‌شده اعمال می‌شود.
- در مسیر درخواست Django هیچ فراخوانی async/streaming برای مدل استفاده نمی‌شود. پاسخ‌ها شیءهای غیرstreaming از نوع `ChatResponse` هستند و کد `response.message.tool_calls` و `response.message.content` را می‌خواند.
- خطاهای `chat()` در هر دو حلقه مدیریت می‌شوند:
  - عامل پشتیبانی رشتهٔ عذرخواهی ثابت برمی‌گرداند و `support_model_error` را ثبت می‌کند.
  - عامل ریسک گزارش متنی `INSUFFICIENT DATA` برمی‌گرداند و `risk_model_error` را ثبت می‌کند.
  - عامل مدیر `manager_agent_error` را ثبت و خطا را دوباره پرتاب می‌کند؛ حلقهٔ ابزار پشتیبانی خطای حاصل را می‌گیرد و به‌صورت نتیجهٔ خطای ابزار به Mira برمی‌گرداند.

## مسئولیت‌های پایگاه داده

### پایگاه دادهٔ رابطه‌ای (SQLite از طریق ORM جنگو)

- **جدول‌های کسب‌وکار**: `Product`، `Order`، `RefoundRequest`، `Tracking` (اپ orders)؛ `Conversation`، `Message`، `AgentLog` (اپ support).
- **هویت/نشست/مدیریت**: جدول‌های کاربر/گروه/مجوز جنگو، نشست‌ها، گزارش مدیریت، انواع محتوا و جدول مهاجرت‌ها.
- **مسیرهای نوشتن در استفادهٔ عادی وب**:
  - `support.views.chat` مدل `Conversation` (در اولین استفاده)، پیام `Message` کاربر، پیام `Message` دستیار و از طریق عامل‌ها رکوردهای `AgentLog` را می‌نویسد.
  - اقدامات staff/مدیریت می‌توانند از طریق بخش مدیریت Django داده‌های کسب‌وکار را تغییر دهند.
- **مسیرهای خواندن**:
  - صفحات سفارش `Order`، `RefoundRequest`، `Conversation` و `Message` را می‌خوانند.
  - ابزارهای عامل `Order`، `RefoundRequest` و `Tracking` را با فیلتر `user_id` می‌خوانند.
  - حلقه‌های عامل درخواست/پاسخ/داده‌های ابزار را در `AgentLog` ثبت می‌کنند.
- **هیچ محدودیت طرح‌واره‌ای** یکتایی `Conversation` برای هر `(user, order)` را تضمین نمی‌کند، `Order.tracking_number` یکتا نیست و محدودیتی وجود ندارد که `RefoundRequest.user` با `Order.user` یکی باشد؛ نماها به semanticsهای `get_or_create`/`get` تکیه می‌کنند.

### پایگاه دادهٔ برداری (ChromaDB)

- ChromaDB فقط قطعات سند و بردارها/شناسه‌های آن‌ها را برای مجموعهٔ RAG نگه می‌دارد، نه سفارش یا رکورد مشتری را.
- داده‌ها جداگانه در `./chromadb/` (`chroma.sqlite3` به‌همراه فایل‌های segment) قرار دارند. قطعات نتیجه به‌صورت متن ساده به عامل برمی‌گردند و به ردیف‌های SQLite متصل نمی‌شوند.
- دادهٔ ابزارهای کسب‌وکار و متن سیاست‌های RAG از طریق همان رونوشت پیام‌ها به‌شکل نتیجهٔ JSON ابزار به مدل می‌رسند، اما از دو انبار متفاوت می‌آیند و هدف‌های متفاوتی دارند: SQLite رکوردهای مشخص مشتری را با منبع فراهم می‌کند، در حالی که ChromaDB دانش عمومی سیاست/محصول شرکت را ارائه می‌دهد.

## مستندات مرتبط

- [پایگاه داده](database.md)
- [سفارش‌ها](orders.md)
- [عامل هوش مصنوعی](ai-agent.md)
- [ابزارها](tools.md)
- [RAG](rag.md)
- [پیکربندی](configuration.md)
