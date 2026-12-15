# پیکربندی

این سند همهٔ پیکربندی‌های واقعی موجود در ShadRAG را فهرست می‌کند و مقادیری را که در ماژول‌های پایتون سخت‌کد شده‌اند مشخص می‌سازد. ShadRAG **بارگذاری `.env` را پیاده‌سازی نمی‌کند** و تنظیمات برنامه را از متغیرهای محیطی نمی‌خواند. تنها استفاده از `os.environ` در پروژه، مقدار پیش‌فرض `DJANGO_SETTINGS_MODULE` در `manage.py`، `core/asgi.py` و `core/wsgi.py` است. به همین دلیل فایل `.env.example` ارائه نشده است؛ چنین فایلی توسط کد خوانده نمی‌شود.

## تنظیمات Django (`core/settings.py`)

| تنظیم | مقدار واقعی در کد | توضیح |
|---|---|---|
| `BASE_DIR` | `Path(__file__).resolve().parent.parent` | مسیر ریشهٔ پروژه. |
| `SECRET_KEY` | رشتهٔ سخت‌کدشدهٔ تولیدشده توسط Django (`'django-insecure-...'`) که در `core/settings.py` ثبت شده است | پیش‌فرض توسعه. در هر استقرار واقعی/تولیدی باید با یک کلید محرمانه جای‌گزین شود؛ در کد فعلی از طریق متغیر محیطی قابل‌پیکربندی نیست. |
| `DEBUG` | `True` | حالت توسعه؛ خطاهای مفصلی را نمایش می‌دهد. |
| `ALLOWED_HOSTS` | `[]` | فهرست خالی؛ میزبان‌های توسعهٔ محلی با رفتار `DEBUG` جنگو کار می‌کنند؛ استقرار خارجی نیازمند پیکربندی است. |
| `INSTALLED_APPS` | اپ‌های contrib جنگو: `admin`، `auth`، `contenttypes`، `sessions`، `messages`، `staticfiles`؛ اپ‌های محلی: `orders`، `support` | بدون DRF و بدون اپ جانبی Django. |
| `MIDDLEWARE` | `SecurityMiddleware`، `SessionMiddleware`، `CommonMiddleware`، `CsrfViewMiddleware`، `AuthenticationMiddleware`، `MessageMiddleware`، `XFrameOptionsMiddleware` | پشتهٔ استاندارد Django؛ حفاظت CSRF فعال است. |
| `ROOT_URLCONF` | `'core.urls'` | مسیریابی ریشه در `core/urls.py`. |
| `TEMPLATES` | `DjangoTemplates`، `DIRS: ['templates']`، `APP_DIRS: True`، context processorهای `request`، `auth`، `messages` | مقدار `DIRS` مسیر نسبی است، بنابراین نسبت به پوشهٔ کاری فرایند حل می‌شود؛ مثلاً فرمان‌ها را از ریشهٔ مخزن اجرا کنید. |
| `WSGI_APPLICATION` | `'core.wsgi.application'` | پیکربندی استاندارد WSGI. |
| `DATABASES['default']` | `ENGINE: 'django.db.backends.sqlite3'`، `NAME: BASE_DIR / 'db.sqlite3'` | پایگاه دادهٔ فایل SQLite. |
| `AUTH_PASSWORD_VALIDATORS` | پیش‌فرض‌های Django: `UserAttributeSimilarityValidator`، `MinimumLengthValidator`، `CommonPasswordValidator`، `NumericPasswordValidator` | اعتبارسنجی استاندارد برای جریان‌های تعیین رمز (`createsuperuser` / `changepassword` / مدیریت)؛ ورود فقط احراز هویت می‌کند. |
| `LANGUAGE_CODE` | `'en-us'` | قالب‌ها HTML انگلیسی‌اند؛ دادهٔ fixture فارسی به‌صورت متن ذخیره می‌شود و هیچ فایل ترجمه/بومی‌سازی i18n برای رابط کاربری وجود ندارد. |
| `TIME_ZONE` | `'UTC'` | مقدار `USE_TZ = True`؛ ابزارها برای برخی خروجی‌ها از `timezone.now()` / `timezone.localtime()` استفاده می‌کنند. |
| `USE_I18N` | `True` | پیش‌فرض Django. |
| `USE_TZ` | `True` | تاریخ‌زمان‌های آگاه به منطقهٔ زمانی. |
| `STATIC_URL` | `'static/'` | بدون `STATICFILES_DIRS`، بدون `STATIC_ROOT` و بدون پوشهٔ static؛ قالب‌ها از CSS/JS درون‌خطی و فونت/آیکون CDN استفاده می‌کنند. |
| `MAILERS` | `{'default': {'BACKEND': 'django.core.mail.backends.console.EmailBackend'}}` | **کلید غیراستاندارد**: تنظیم ایمیل داخلی Django با نام `EMAIL_BACKEND` است؛ `MAILERS` در Django 6 کلید شناخته‌شده‌ای نیست و هیچ کد منبعی آن را نمی‌خواند یا ایمیلی نمی‌فرستد. آن را جای‌نگهدار بلااستفاده/احتمالاً اشتباه در نظر بگیرید و برای قابلیت ایمیل به آن اتکا نکنید. |
| `LOGIN_REDIRECT_URL` | `'/orders/'` | پس از POST موفق `LoginView` در نبود `next` استفاده می‌شود. |
| `LOGOUT_REDIRECT_URL` | `'/login/'` | پس از POST مربوط به `LogoutView` استفاده می‌شود. |
| `LOGIN_URL` | `'/login/'` | توسط هدایت‌های `@login_required` و `@staff_member_required` استفاده می‌شود. |

تنظیماتی که در `settings.py` وجود ندارند (و بنابراین از پیش‌فرض‌های Django استفاده می‌کنند یا پیاده‌سازی ندارند):

- بدون `MEDIA_URL`/`MEDIA_ROOT` و بدون پردازش بارگذاری فایل.
- بدون `DEFAULT_AUTO_FIELD` صریح (کلیدهای اصلی `BigAutoField` در مهاجرت‌های مدل‌ها تولید شده‌اند).
- بدون `AUTH_USER_MODEL` سفارشی (از `auth.User` پیش‌فرض Django استفاده می‌شود).
- بدون `EMAIL_BACKEND`، `EMAIL_HOST` و مانند آن (به‌جز `MAILERS` غیراستاندارد بالا).
- بدون بسته/سرآیند CORS، بدون تنظیمات REST framework و بدون پیکربندی Celery/Redis/cache.
- بدون دیکشنری پیکربندی logging؛ کد از loggerهای ماژول (`logging.getLogger(__name__)`) با پیش‌فرض‌های Django استفاده می‌کند.
- بدون استخر اتصال پایگاه داده یا تنظیمات اضافی DB؛ گزینه‌های SQLite همان پیش‌فرض‌های Django هستند.
- بدون تجزیهٔ متغیر محیطی برای تنظیمات Django.

## پیکربندی احراز هویت و نشانی‌ها

الگوهای ریشهٔ `core/urls.py`:

```python
urlpatterns = [
    path("admin/", admin.site.urls),

    # INDEX PAGE
    path("", TemplateView.as_view(template_name="home/index.html"), name="index"),

    # AUTHENTICATION
    path("login/", auth_views.LoginView.as_view(template_name="accounts/login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),

    # INTERNAL APP
    path("orders/", include("orders.urls")),
    path("support/", include("support.urls")),
]
```

نشانی ثبت‌نام یا بازیابی رمز عبور سفارشی وجود ندارد. ساخت کاربر و مدیریت رمز عبور از طریق بخش مدیریت Django (`/admin/`) و فرمان‌های مدیریتی (`createsuperuser`، `changepassword`، `shell`) در دسترس است.

## پیکربندی سخت‌کدشدهٔ هوش مصنوعی/عامل (`support/agents.py`)

| ثابت/مقدار | مکان | مقدار | توضیح |
|---|---|---|---|
| `MODEL_NAME` | `support/agents.py` | `"gemma4:e2b"` | برای همهٔ فراخوانی‌های `ollama.chat(...)` (Mira، مدیر، ریسک) استفاده می‌شود. بدون امکان بازنویسی از محیط. |
| `MAX_SUPPORT_TOOL_ROUNDS` | `support/agents.py` | `8` | حداکثر دورهای حلقهٔ ابزار Ollama برای Mira. |
| `MAX_RISK_TOOL_ROUNDS` | `support/agents.py` | `4` | حداکثر دورهای حلقهٔ ابزار عامل ریسک. |
| `SUPPORT_SYSTEM_PROMPT` | `support/agents.py` | رشتهٔ چندخطی | پرامپت سیستمی ثابت Mira. برای تغییر رفتار همین ثابت را ویرایش کنید؛ به ناسازگاری‌های پرامپت/هویت (مثلاً اشارهٔ «CoolBreeze AC») توجه داشته باشید. |
| `MANAGER_SYSTEM_PROMPT` | `support/agents.py` | رشتهٔ چندخطی | پرامپت عامل مدیر؛ شامل برچسب `CASE SUMMARY PROVIDED BY MAYA` است. |
| `RISK_SYSTEM_PROMPT` | `support/agents.py` | رشتهٔ چندخطی | پرامپت تحلیل‌گر ریسک کلاهبرداری. |
| `SUPPORT_TOOLS` | `support/agents.py` | فهرست ۵ طرح‌وارهٔ ابزار | ابزارهای سفارش، بازپرداخت، تحویل، ارجاع و دانش‌نامه. |
| `RISK_TOOLS` | `support/agents.py` | فهرست ۱ طرح‌وارهٔ ابزار | فقط `get_customer_risk_profile`. |
| `allowed_tools` (پشتیبانی) | داخل `run_support_agent` | مجموعهٔ ۵ نام | محدودکنندهٔ فراخوانی‌های ابزار LLM. |
| `allowed_tools` (ریسک) | داخل `run_risk_agent` | `{"get_customer_risk_profile"}` | محدودکنندهٔ فراخوانی‌های ابزار LLM برای ریسک. |
| الگوهای اعتبارسنجی ارجاع | `is_explicit_manager_request` | فهرست‌های regex/زیررشتهٔ سخت‌کدشده | الگوهای درخواست مدیر/انسان انگلیسی و فارسی؛ برای گسترش، تابع را ویرایش کنید. |
| اعتبارسنجی دلیل بازپرداخت | `has_customer_provided_refund_reason` | فهرست عبارت‌های عمومی سخت‌کدشده، حداقل طول ۵ | بررسی زیررشته‌ای در برابر پیام‌های نرمال‌شدهٔ کاربر. |
| پیام‌های جای‌گزین | داخل توابع عامل | رشته‌های سخت‌کدشده | متن انگلیسی ثابت برای خطای مدل، نبود محتوا، سقف دورها یا ارجاع مسدودشده. |
| رشته‌های توضیح و طرح‌وارهٔ ابزار | `SUPPORT_TOOLS`، `RISK_TOOLS` | دیکشنری‌های JSON | باید با نام‌های پیاده‌سازی‌شده در `execute_tool`/`support/tools.py` همخوان باشند؛ اعتبارسنجی خودکار طرح‌واره وجود ندارد. |

### پیکربندی میزبان/مدل Ollama

- برنامه `ollama.chat` را از طریق `from ollama import chat` صدا می‌زند و پارامتر `host`، `client` یا timeout نمی‌فرستد.
- ShadRAG تنظیم `OLLAMA_HOST` تعریف نمی‌کند و متغیر محیطی برای Ollama نمی‌خواند؛ به رفتار نشانی/اتصال محلی پیش‌فرض بستهٔ پایتونی `ollama` تکیه می‌کند.
- برای تغییر مدل، مقدار `MODEL_NAME` را در `support/agents.py` ویرایش کنید و مدل جدید را با `ollama pull <model>` دریافت کنید و سازگاری tool-calling آن را بررسی کنید. انتخابگر مدل در رابط کاربری یا تنظیمات وجود ندارد.
- هیچ گزینهٔ سیستمی/ابزاری (temperature، top_p، پنجرهٔ زمینه، seed، streaming) پیکربندی نشده است.

## پیکربندی سخت‌کدشدهٔ RAG/ChromaDB (`support/rag.py`)

| ثابت/مقدار | مکان | مقدار واقعی | توضیح |
|---|---|---|---|
| کلاینت ChromaDB | سطح ماژول `support/rag.py` | `chromadb.PersistentClient(path="./chromadb")` | مسیر نسبی به CWD فرایند؛ هنگام import باز می‌شود، نه بر پایهٔ `BASE_DIR`. |
| تابع برداری | `support/rag.py` | `DefaultEmbeddingFunction()` از `chromadb.utils.embedding_functions` | تابع پیش‌فرض داخلی ChromaDB؛ نام مدلی در ShadRAG پیکربندی نشده است. بعد بردار ذخیره‌شدهٔ مشاهده‌شده: ۳۸۴. |
| نام مجموعه | `support/rag.py` | `"shadrag"` | با `get_or_create_collection(name="shadrag", embedding_function=embedding_fn)` ساخته/باز می‌شود. |
| پوشهٔ ورود اسناد | `load_documents()` | `"docs/policy/"` | مسیر نسبی؛ فایل‌های `.pdf` را با `os.listdir` (بدون مرتب‌سازی) پویش می‌کند. |
| اندازهٔ قطعه | `chunk_text(text, size=1000)` | پیش‌فرض `1000` | در `load_documents()` به‌صورت `chunk_text(raw_text, size=1000)` صدا زده می‌شود؛ شمارندهٔ تقریبی کاراکتر بر پایهٔ طول کلمات با فاصله؛ بدون هم‌پوشانی. |
| شناسه‌های قطعه | `load_documents()` | `f"{filename}_{i}"` | شناسه‌های قطعی؛ هیچ فرادادهٔ سفارشی به `collection.add` فرستاده نمی‌شود. |
| تعداد نتایج بازیابی | `search_knowledge_base()` | `n_results=3` | پرس‌وجوی ثابت ۳ نتیجهٔ برتر ChromaDB؛ بدون آستانهٔ امتیاز یا فیلتر فراداده. |
| پیام نبود بازیابی | `search_knowledge_base()` | `"No relevant information found in company documents."` | رشتهٔ ثابت برگشتی وقتی `results["documents"][0]` خالی است. |
| تنظیمات فاصله/متریک/شاخص | در کد ShadRAG تنظیم نشده | طرح‌وارهٔ ذخیره‌شدهٔ مجموعه پیکربندی پیش‌فرض/ثبت‌شدهٔ Chroma را نشان می‌دهد: HNSW با `space: l2`، `ef_construction: 100`، `max_neighbors: 16`، `ef_search: 100`، `batch_size: 100` | برگرفته از فرادادهٔ فقط‌خواندنی Chroma؛ تغییر آن نیازمند تغییر کد/پیکربندی است و در تنظیمات Django در دسترس نیست. |

قرارداد کامل ورود/بازیابی و محدودیت‌ها (ورود دستی، بدون reset/upsert، ناسازگاری PDF گارانتی) را در [RAG](rag.md) ببینید.

## پیکربندی وابستگی‌ها و پایتون

### `requirements.txt`

```text
django
ollama
chromadb
pypdf
```

- چهار وابستگی بدون نسخهٔ ثابت. دستور `pip install -r requirements.txt` آخرین نسخه‌های سازگار موجود در زمان نصب را نصب می‌کند. `pypdf` در `support/rag.py`، `chromadb` در `support/rag.py`، `ollama` در `support/agents.py` و `test_ai.py` و `django` در کل پروژه استفاده می‌شود.
- بدون pin/constraint/hash نسخه؛ بدون `requirements-dev.txt`، `pyproject.toml`، `setup.py`، `poetry.lock` یا `Pipfile.lock`.

### `Pipfile`

```toml
[[source]]
url = "https://pypi.org/simple"
verify_ssl = true
name = "pypi"

[packages]

[dev-packages]

[requires]
python_version = "3.13"
```

- **ناسازگاری**: بخش‌های `[packages]` و `[dev-packages]` خالی هستند در حالی که `requirements.txt` چهار وابستگی زمان اجرا دارد. `Pipfile` فقط منبع PyPI، تأیید SSL و پایتون ۳٫۱۳ را مشخص می‌کند.
- فایل `Pipfile.lock` وجود ندارد.
- فایل `.vscode/settings.json` مقدار `"python-envs.defaultEnvManager": "ms-python.python:pipenv"` را تعیین می‌کند که ترجیح ویرایشگر برای Pipenv را نشان می‌دهد، اما برنامه با `Pipfile` خالی فعلی بدون افزودن وابستگی‌ها نصب نمی‌شود؛ از pip با `requirements.txt` استفاده کنید. مستندات نصب با pip + `requirements.txt` را توصیه می‌کنند.
- `.gitignore` الگوهای `*Pipfile` و `*Pipfile.lock` را نادیده می‌گیرد؛ با این حال `Pipfile` در مخزن Git ردیابی می‌شود.

### نسخهٔ پایتون و Django

- `Pipfile` پایتون ۳٫۱۳ را اعلام می‌کند؛ فایل‌های `__pycache__` ثبت‌شده `cpython-313` هستند و پایتون محیط بررسی 3.13.5 بود.
- مهاجرت‌ها و توضیحات `core/settings.py` به **Django 6.1.3** اشاره می‌کنند (`orders/migrations/0001_initial.py`، `support/migrations/0001_initial.py` و کامنت‌های `core/settings.py`). فایل `requirements.txt` نسخهٔ Django را ثابت نمی‌کند؛ نصب نسخهٔ ناسازگار با مهاجرت‌ها/رفتار ثبت‌شده ریسک بازتولیدپذیری است. برای رفتار همخوان از پایتون ۳٫۱۳ و نسخه‌ای از Django سازگار با 6.1.3 استفاده کنید.

### سایر فایل‌های پیکربندی

- فایل‌های `manage.py`، `core/asgi.py` و `core/wsgi.py` مقدار `DJANGO_SETTINGS_MODULE` را با `os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')` تنظیم می‌کنند. این تنها تعامل پروژه با متغیر محیطی است.
- فایل `utils/identifiers/random.py` از `django.utils.timezone` و `secrets.randbelow(1_000_000)` استفاده می‌کند؛ پیشوند/قالب آن جز با ویرایش کد قابل‌پیکربندی نیست.
- `.gitignore` الگوهای `*.sqlite3`، `__pycache__/`، `*.pyc`، خروجی‌های media/static، لاگ‌ها، فایل‌های IDE و `*Pipfile`/`*Pipfile.lock` را نادیده می‌گیرد.
- هیچ فایل `.env`، `.env.example`، Dockerfile، docker-compose، گردش کار CI، پیکربندی nginx/gunicorn یا پیکربندی نشانی پایگاه داده وجود ندارد.

## ملاحظات امنیتی و استقرار پیکربندی (وضعیت فعلی)

موارد زیر ویژگی‌های پیکربندی فعلی هستند، نه قابلیت‌های سخت‌سازی پیاده‌سازی‌شده:

- مقادیر `DEBUG = True` و `SECRET_KEY` سخت‌کدشده در کد ثبت‌شده پیش‌فرض‌های توسعه‌اند و برای محیط تولید مناسب نیستند.
- مقدار `ALLOWED_HOSTS = []` برای نشانی‌های توسعهٔ محلی کار می‌کند؛ استقرار خارجی نیازمند پیکربندی است (در حال حاضر ویرایش دستی تنظیمات چون پشتیبانی محیطی وجود ندارد).
- هیچ تنظیم امنیتی HTTPS (مانند کوکی‌های امن/HSTS) فراتر از پیش‌فرض‌های Django پیکربندی نشده است.
- نمای `support.views.chat` فاقد `@login_required`/`@require_POST` است و JSON را بدون مدیریت استثنا تجزیه می‌کند؛ نمای `orders.views.orders_detail` سفارش‌ها را به `request.user` محدود نمی‌کند؛ `support/urls.py` مسیر SSE مورد اشارهٔ قالب کارکنان را ندارد؛ و `orders/admin.py` شامل مسیر نامعتبر `order__trucking_number` در `TrackingAdmin.search_fields` است. این‌ها رفتارهای کد منبع هستند که پیش از استقرار یا توسعه باید در نظر گرفته شوند.
- فایل `.env.example` به‌عمد وجود ندارد زیرا پیکربندی بر پایهٔ محیط پیاده‌سازی نشده است.

## مستندات مرتبط

- [نصب و راه‌اندازی](installation.md) — فرمان‌های مبتنی بر این پیکربندی.
- [معماری](architecture.md) — نحوهٔ شکل‌دهی این تنظیمات به جریان درخواست.
- [RAG](rag.md) — مسیر/مجموعه/ورود اسناد ChromaDB.
- [عامل هوش مصنوعی](ai-agent.md) — ثابت‌های مدل/پرامپت/ابزار.
- [عیب‌یابی](troubleshooting.md) — رفع خطاهای پیکربندی/زمان اجرا.
