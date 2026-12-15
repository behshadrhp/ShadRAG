# ساختار پروژه

این سند فایل‌های مخزن را نقشه‌برداری و نقش واقعی هر بخش را بر اساس بررسی کد توضیح می‌دهد. پوشه‌های `docs/en/` و `docs/fa/` همین مجموعهٔ مستندات دوزبانه هستند؛ پوشهٔ `docs/policy/` شامل PDFهای اصلی دانش‌نامهٔ RAG است و باید دست‌نخورده باقی بماند.

## درخت پوشه‌ها

```text
ShadRAG/
├── manage.py
├── requirements.txt
├── Pipfile
├── LICENSE
├── README.md
├── test_ai.py
├── .gitignore
├── .vscode/
│   └── settings.json
├── core/
│   ├── __init__.py
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
├── orders/
│   ├── __init__.py
│   ├── apps.py
│   ├── models.py
│   ├── views.py
│   ├── urls.py
│   ├── admin.py
│   ├── tests.py
│   ├── fixtures/
│   │   ├── orders_fixtures_en.json
│   │   └── orders_fixtures_fa.json
│   └── migrations/
│       ├── __init__.py
│       └── 0001_initial.py
├── support/
│   ├── __init__.py
│   ├── apps.py
│   ├── models.py
│   ├── agents.py
│   ├── tools.py
│   ├── rag.py
│   ├── views.py
│   ├── urls.py
│   ├── admin.py
│   ├── tests.py
│   └── migrations/
│       ├── __init__.py
│       └── 0001_initial.py
├── templates/
│   ├── accounts/
│   │   └── login.html
│   ├── home/
│   │   └── index.html
│   ├── orders/
│   │   ├── order_list.html
│   │   └── order_detail.html
│   └── support/
│       ├── dashboard_base.html
│       ├── dashboard.html
│       └── conversation_detail.html
├── utils/
│   └── identifiers/
│       └── random.py
├── docs/
│   ├── en/          # مجموعه مستندات انگلیسی
│   ├── fa/          # مجموعه مستندات فارسی
│   └── policy/
│       ├── product_faq.pdf
│       ├── refund_policy.pdf
│       └── warranty_policy.pdf
├── chromadb/        # فایل‌های ذخیره‌شدهٔ ChromaDB (دادهٔ زمان اجرا/انبار برداری)
└── db.sqlite3       # پایگاه دادهٔ محلی SQLite (زمان اجرا؛ در gitignore)
```

پوشه‌های `__pycache__/` بایت‌کد تولیدشدهٔ پایتون هستند و فایل منبع نیستند؛ در بالا نیامده‌اند.

## فایل‌های ریشهٔ مخزن

| مسیر | نقش | جزئیات تأییدشده |
|---|---|---|
| `manage.py` | نقطهٔ ورود CLI جنگو | `DJANGO_SETTINGS_MODULE=core.settings` را تنظیم و `execute_from_command_line` را صدا می‌زند. |
| `requirements.txt` | وابستگی‌های پایتون | چهار ورودی بدون نسخهٔ ثابت: `django`، `ollama`، `chromadb`، `pypdf`. |
| `Pipfile` | فرادادهٔ Pipenv | مقدار `python_version = "3.13"` و منبع PyPI را اعلام می‌کند؛ بخش‌های `[packages]` و `[dev-packages]` خالی هستند. فایل `Pipfile.lock` وجود ندارد. |
| `LICENSE` | مجوز | مجوز MIT، Copyright (c) 2026 Behshad RahmanPour. |
| `README.md` | صفحهٔ اصلی پروژه | معرفی انگلیسی، جای‌نگهدار ویدئوی نمایشی، شروع سریع، پیوندهای مستندات. |
| `test_ai.py` | اسکریپت آزمایشی مستقل | از `ollama` توابع `chat`، `generate` و `ChatResponse` را import می‌کند؛ `generate(model="gemma3-4b:latest", prompt="say hello")` را صدا می‌زند و زمان اجرا را چاپ می‌کند. توسط Django import نمی‌شود. در فضای کاری بررسی‌شده در Git ردیابی نشده است. |
| `.gitignore` | قواعد نادیده‌گرفتن | فایل‌های `*.sqlite3`، `__pycache__`، `*.pyc`، خروجی media/static و همچنین الگوهای `*Pipfile` / `*Pipfile.lock` را نادیده می‌گیرد (با وجود اینکه `Pipfile` در مخزن ردیابی می‌شود). |
| `.vscode/settings.json` | تنظیم ویرایشگر | مقدار `"python-envs.defaultEnvManager": "ms-python.python:pipenv"` را تعیین می‌کند و رفتار برنامه را تغییر نمی‌دهد. |

## پوشهٔ `core/` — پیکربندی پروژهٔ Django

| فایل | مسئولیت |
|---|---|
| `core/settings.py` | تنظیمات Django: `SECRET_KEY` سخت‌کدشده، `DEBUG=True`، `ALLOWED_HOSTS=[]`، `INSTALLED_APPS` (اپ‌های contrib جنگو به‌همراه `orders` و `support`)، middleware استاندارد، `TEMPLATES` با `DIRS=['templates']`، پایگاه دادهٔ SQLite، اعتبارسنج‌های رمز، `LANGUAGE_CODE='en-us'`، `TIME_ZONE='UTC'`، `STATIC_URL='static/'`، دیکشنری غیراستاندارد `MAILERS` و نشانی‌های هدایت احراز هویت. هیچ بارگذاری متغیر محیطی ندارد. |
| `core/urls.py` | الگوهای ریشه: `/admin/`، `/` (`home/index.html`)، `/login/`، `/logout/`، include مسیر `/orders/` و include مسیر `/support/`. |
| `core/asgi.py` | برنامهٔ ASGI با `get_asgi_application()` و تنظیم `core.settings`. |
| `core/wsgi.py` | برنامهٔ WSGI با `get_wsgi_application()` و تنظیم `core.settings`. |
| `core/__init__.py` | نشانگر بستهٔ خالی. |

## پوشهٔ `orders/` — اپ مدیریت سفارش‌ها

| فایل | مسئولیت |
|---|---|
| `orders/apps.py` | کلاس `OrdersConfig` با `name = 'orders'`. |
| `orders/models.py` | مدل‌های `Product`، `OrderStatusType`، `Order`، `RefoundRequestStatusType`، `RefoundRequest`، `TrackingStatusType` و `Tracking`؛ تابع `unique_truck_number_string` را از `utils.identifiers.random` به‌عنوان مقدار پیش‌فرض `Order.tracking_number` import می‌کند. |
| `orders/views.py` | نماهای تابعی `orders_list` و `orders_detail` با تزئین‌گر `@login_required`. |
| `orders/urls.py` | مسیرهای `""` → `orders_list` (`name="orders_list"`) و `"<int:order_id>/"` → `orders_detail` (`name="order_detail"`). |
| `orders/admin.py` | ثبت مدل‌های `Product`، `Order`، `RefoundRequest` و `Tracking` در مدیریت Django با نشان‌های وضعیت، فیلترها، جستجو، fieldsetها، autocomplete و بررسی‌های افزودن/تغییر/حذف مخصوص ابرکاربر. شامل مسیر جستجوی نامعتبر `order__trucking_number` در `TrackingAdmin.search_fields` است. |
| `orders/tests.py` | فقط import پیش‌فرض `TestCase` و یک توضیح دارد؛ آزمونی پیاده‌سازی نشده است. |
| `orders/migrations/0001_initial.py` | مهاجرت طرح‌وارهٔ اولیه تولیدشده توسط Django 6.1.3 در تاریخ 2026-12-06؛ به مدل کاربر قابل‌جایگزینی وابسته است. |
| `orders/fixtures/orders_fixtures_en.json` | ۱۶۰ شیء نمونهٔ انگلیسی در پنج مدل (جزئیات در [سفارش‌ها](orders.md)). |
| `orders/fixtures/orders_fixtures_fa.json` | ۱۶۰ شیء نمونهٔ فارسی با همان کلیدهای اصلی و ساختار، فیلدهای متنی بومی‌سازی‌شده و رمزهای غیرقابل‌استفادهٔ کاربران (`!`). |

## پوشهٔ `support/` — گفتگوها، عامل‌های هوش مصنوعی، ابزارها، RAG و نماهای کارکنان

| فایل | مسئولیت |
|---|---|
| `support/apps.py` | کلاس `SupportConfig` با `name = 'support'`. |
| `support/models.py` | مدل‌های `Conversation` (با propertyهای `manager_involved` و `risk_assessed`)، `MessageRoleType`، `Message`، `AgentLogEventType` و `AgentLog`. |
| `support/agents.py` | هماهنگی مدل و پرامپت‌ها: ثابت‌های `MODEL_NAME = "gemma4:e2b"`، `MAX_SUPPORT_TOOL_ROUNDS = 8` و `MAX_RISK_TOOL_ROUNDS = 4`؛ توابع کمکی اعتبارسنجی/سریال‌سازی/گزارش‌گیری؛ طرح‌واره‌های JSON ابزار `SUPPORT_TOOLS` و `RISK_TOOLS`؛ `execute_tool`؛ `run_support_agent`؛ `run_manager_agent`؛ `run_risk_agent` و سه ثابت پرامپت سیستمی. |
| `support/tools.py` | پیاده‌سازی توابع ابزار: `get_order_details`، `get_refund_history`، `check_delivery_status`، `get_customer_risk_profile` و `rag_knowledge`؛ تابع `search_knowledge_base` را از `support.rag` import می‌کند. همچنین `RefoundRequestStatusType` را برای ساخت شمارش‌های وضعیت ریسک import می‌کند. |
| `support/rag.py` | نمونهٔ سطح ماژول `chromadb.PersistentClient(path="./chromadb")`، `DefaultEmbeddingFunction()` و `get_or_create_collection(name="shadrag", ...)`؛ توابع `chunk_text(text, size=1000)`، `load_documents()` و `search_knowledge_base(query)`. |
| `support/views.py` | نقطهٔ پایانی JSON به نام `chat` (بدون تزئین‌گر ورود/POST)، نمای `dashboard` و نمای `conversation_detail` مخصوص staff. |
| `support/urls.py` | مسیرهای `chat/<int:order_id>/` (بدون نام)، `dashboard/` و `dashboard/<int:conversation_id>/`. مسیر SSE برای `stream` وجود ندارد. |
| `support/admin.py` | ثبت‌های سفارشی مدیریت برای `Conversation`، `Message` و `AgentLog` با inlineهای فقط‌خواندنی گزارش/پیام، نشان‌ها، قالب‌بندی JSON، annotateهای پیشرفت/ویژگی‌ها و قلاب‌های مجوز. |
| `support/tests.py` | فقط جای‌نگهدار پیش‌فرض؛ بدون آزمون. |
| `support/migrations/0001_initial.py` | مهاجرت طرح‌وارهٔ اولیه تولیدشده توسط Django 6.1.3 در 2026-12-06؛ به `orders.0001_initial` و مدل کاربر قابل‌جایگزینی وابسته است. |

## پوشهٔ `templates/` — رابط کاربری رندرشده در سرور

همهٔ قالب‌ها در پوشهٔ سطح بالای `templates/` هستند که از طریق `TEMPLATES[0]["DIRS"]` پیکربندی شده است. قالب‌ها از CSS و JavaScript درون‌خطی و پیوندهای خارجی Google Fonts و Material Symbols استفاده می‌کنند.

| قالب | نقش |
|---|---|
| `templates/accounts/login.html` | صفحهٔ ورود مستقل برای `LoginView` جنگو؛ فرم نام کاربری/رمز، توکن CSRF، مقدار پنهان `next`، نمایش خطا و کلید نمایش/مخفی‌سازی رمز. |
| `templates/home/index.html` | صفحهٔ عمومی اصلی؛ پیوند به ورود، سفارش‌ها و داشبورد کارکنان؛ دکمهٔ تم کلاس بدنه را تغییر می‌دهد اما CSS حالت تیره ندارد؛ سال جاری را با JavaScript نمایش می‌دهد. |
| `templates/orders/order_list.html` | کارت‌های سفارش مشتری واردشده با نشان وضعیت، نمایش مبلغ با نماد `₹`، پیوند جزئیات سفارش و فرم خروج. |
| `templates/orders/order_detail.html` | جزئیات سفارش، فهرست بازپرداخت‌ها، پیام‌های قبلی گفتگو، پنل گفتگوی پنهان با `showChat()`/`hideChat()` و JavaScript `fetch()` که JSON را با `X-CSRFToken` به `/support/chat/{{ order.id }}/` می‌فرستد. |
| `templates/support/dashboard_base.html` | قالب پایهٔ صفحات کارکنان (`block`های `title`، `page_title`، `extra_css`، `content`، `extra_js`)، نوار کناری، نوار بالا و فرم خروج. |
| `templates/support/dashboard.html` | جدول فهرست گفتگوها با مشتری، سفارش، محصول، `manager_involved`، `risk_assessed`، وضعیت سفارش، تاریخ و پیوند جزئیات. |
| `templates/support/conversation_detail.html` | نمایش رونوشت گفتگو و گزارش فعالیت عامل‌ها برای کارکنان با رندر درختی JSON؛ JavaScript اتصال `EventSource('/support/dashboard/stream/<id>/')` را تلاش می‌کند که مسیر آن در بک‌اند پیاده‌سازی نشده است. |

## پوشهٔ `utils/`

- فایل `utils/identifiers/random.py` تابع `unique_truck_number_string()` را با `timezone.now()` و `secrets.randbelow(1_000_000)` تعریف می‌کند و رشتهٔ `TRK<YY><MM><6 digits>` را برمی‌گرداند. با وجود نام تابع، بررسی یا تضمین یکتایی وجود ندارد و `Order.tracking_number` محدودیت unique ندارد.
- در `utils/` و `utils/identifiers/` فایل `__init__.py` وجود ندارد؛ Python آن‌ها را از مسیر ریشهٔ پروژه در `sys.path` به‌صورت namespace package حل می‌کند.

## پوشهٔ `docs/`

- `docs/policy/product_faq.pdf` (۴ صفحه)، `docs/policy/refund_policy.pdf` (۴ صفحه) و `docs/policy/warranty_policy.pdf` (۵ صفحه): PDFهای دانش‌نامه که با `support/rag.py:load_documents()` خوانده می‌شوند. محتوای استخراج‌شده و ناهنجاری فایل گارانتی/بازپرداخت در [RAG](rag.md) توضیح داده شده است. این فایل‌ها تغییر نکرده‌اند.
- `docs/en/`: مستندات انگلیسی (۱۳ فایل Markdown شامل `README.md`).
- `docs/fa/`: مستندات فارسی (۱۳ فایل Markdown شامل `README.md`).

## پوشه‌های زمان اجرا / تولیدشده

| مسیر | ماهیت |
|---|---|
| `chromadb/` | انبار برداری ذخیره‌شده که `chromadb.PersistentClient(path="./chromadb")` استفاده می‌کند. در فضای کاری بررسی‌شده شامل `chroma.sqlite3` و یک پوشهٔ segment با فایل‌های باینری شاخص است؛ پایگاه دادهٔ Chroma یک مجموعهٔ `shadrag` با ۱۲ بردار دارد. هنگام import شدن `support.rag` باز می‌شود و با `load_documents()` قابل ایجاد/به‌روزرسانی است. آن را دستی ویرایش نکنید. |
| `db.sqlite3` | پایگاه دادهٔ SQLite در `BASE_DIR / "db.sqlite3"` که با مهاجرت‌ها ایجاد/به‌روزرسانی می‌شود. در `.gitignore` (`*.sqlite3`) نادیده گرفته شده است. شامل جدول‌های استاندارد auth/admin/session و جدول‌های اپلیکیشن است؛ در فضای کاری بررسی‌شده داده‌های نمونه، گفتگوها و گزارش‌ها را دارد. |
| `__pycache__/` | بایت‌کد پایتون تولیدشده با اجرا/کامپایل کد؛ در `.gitignore` نادیده گرفته می‌شود. |

## بخش‌های غایب یا پیاده‌سازی‌نشده در درخت پروژه

- هیچ پوشهٔ `orders/management/` یا `support/management/` با فرمان مدیریتی وجود ندارد؛ فرمانی برای ورود/بازنشانی RAG نیست.
- پوشهٔ دارایی‌های ایستا یا خط لولهٔ CSS/JS پیکربندی نشده؛ همهٔ استایل‌ها درون‌خطی هستند.
- قالب/مسیر ثبت‌نام، بازیابی رمز عبور یا پروفایل وجود ندارد؛ فقط ورود/خروج و مدیریت کاربران در بخش مدیریت موجود است.
- آزمونی در `orders/tests.py` یا `support/tests.py` پیاده‌سازی نشده است.
- نقطهٔ پایانی stream برای کلاینت SSE صفحهٔ جزئیات گفتگو وجود ندارد.
- بارگذار `.env` یا ماژول پیکربندی با متغیر محیطی وجود ندارد.
- پیکربندی Docker/Redis/PostgreSQL وجود ندارد و کد منبع به آن نیاز ندارد.
