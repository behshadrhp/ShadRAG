# مستندات ShadRAG (فارسی)

ShadRAG یک برنامهٔ وب سبک و محلی برای پشتیبانی مشتریان با هوش مصنوعی است که برای یک شرکت خیالی تهویه مطبوع ساخته شده است. این پروژه با Django و SQLite توسعه یافته، برای استنتاج مدل زبانی به‌صورت محلی از Ollama (مدل `gemma4:e2b`) استفاده می‌کند و برای Retrieval-Augmented Generation (RAG) روی اسناد PDF سیاست‌ها در `docs/policy/` از ChromaDB بهره می‌برد.

این پوشه نسخهٔ فارسی مستندات است. نسخهٔ انگلیسی با ساختار هم‌ارز در [`../en/README.md`](../en/README.md) قرار دارد و صفحهٔ اصلی پروژه در [`../../README.md`](../../README.md) است.

## نقشهٔ مستندات

| سند | محتوای اصلی |
|---|---|
| [نصب و راه‌اندازی](installation.md) | راهنمای ده‌مرحله‌ای اجرای محلی: دریافت کد، محیط مجازی، وابستگی‌ها، Ollama، دریافت مدل، مهاجرت‌ها، fixture، اجرای سرور، ورود و آزمایش. |
| [معماری](architecture.md) | معماری سامانه و نمودارهای Mermaid برای احراز هویت، اجرای عامل هوش مصنوعی، بازیابی RAG و استعلام سفارش. |
| [ساختار پروژه](project-structure.md) | نقشهٔ فایل‌به‌فایل مخزن و مسئولیت هر بخش. |
| [پایگاه داده](database.md) | مدل‌ها و فیلدهای SQLite/Django، روابط، محدودیت‌ها، مهاجرت‌ها، fixtureها و انبار برداری ChromaDB. |
| [سفارش‌ها](orders.md) | مدل‌ها، نماها، مسیرها، مدیریت Django، ساختار fixture، تفاوت فارسی/انگلیسی و نکات کنترل دسترسی در اپ `orders`. |
| [عامل هوش مصنوعی](ai-agent.md) | عامل پشتیبانی Mira، عامل مدیر، عامل ریسک، پرامپت‌ها، فراخوانی Ollama، حلقه‌های ابزار، گزارش‌گیری، زمینه و حالت‌های خطا. |
| [ابزارها](tools.md) | مرجع کامل هر شش ابزار عامل: نام، توضیح، هدف، طرح‌وارهٔ ورودی، پارامترهای اجباری/اختیاری، ساختار خروجی، منطق اجرا، خطا و نمونه. |
| [RAG](rag.md) | ورود اسناد PDF، قطعه‌بندی، پیکربندی ChromaDB، بازیابی، استفاده توسط عامل، محتوای دانش‌نامه و محدودیت‌ها. |
| [رابط کاربری](frontend.md) | قالب‌های Django، صفحه‌ها، ناوبری، جاوااسکریپت گفتگو، CSRF و وضعیت ناقص SSE. |
| [پیکربندی](configuration.md) | همهٔ تنظیمات Django و ثابت‌های سخت‌کدشدهٔ برنامه؛ تأیید اینکه لایهٔ `.env` یا متغیر محیطی وجود ندارد. |
| [عیب‌یابی](troubleshooting.md) | راه‌حل‌های عملی برای خطاهای راه‌اندازی، وابستگی‌ها، SQLite، Ollama، ChromaDB، ورود PDF، ابزارها، fixtureها و رابط کاربری. |
| [توسعه](development.md) | گردش‌کار، قراردادها، افزودن مدل/ابزار/پرامپت/سند سیاست، بازسازی دانش‌نامه و آزمون‌ها. |

## واقعیت‌های کلیدی تأییدشده از کد

- **ماژول پروژهٔ Django**: `core`؛ پیکربندی مسیرهای ریشه `core.urls`.
- **اپ‌ها**: `orders` و `support`.
- **پایگاه دادهٔ رابطه‌ای**: SQLite در `BASE_DIR / "db.sqlite3"`.
- **انبار برداری**: `chromadb.PersistentClient(path="./chromadb")`، مجموعهٔ `shadrag`، تابع `DefaultEmbeddingFunction()`، بعد بردار ذخیره‌شده `384` و ۱۲ قطعه در فضای کاری بررسی‌شده (۴ قطعه از هر یک از سه PDF سیاست).
- **مدل زبانی**: `support.agents.MODEL_NAME = "gemma4:e2b"` از طریق تابع `chat()` بستهٔ پایتونی `ollama`.
- **عامل‌ها**: `run_support_agent`، `run_manager_agent` و `run_risk_agent` در `support/agents.py`.
- **ابزارها**: `get_order_details`، `get_refund_history`، `check_delivery_status`، `escalate_to_manager`، `search_knowledge_base` و `get_customer_risk_profile` در `support/tools.py`.
- **fixtureها**: `orders/fixtures/orders_fixtures_en.json` و `orders/fixtures/orders_fixtures_fa.json`؛ هر فایل ۱۶۰ رکورد در مدل‌های `auth.user`، `orders.product`، `orders.order`، `orders.refoundrequest` و `orders.tracking` دارد.

## نکات مهم پیاده‌سازی

موارد زیر رفتارها یا محدودیت‌های تأییدشده در کد هستند که پیش از اتکا به مستندات باید بدانید:

1. **املای `RefoundRequest`**: مدل، بخش مدیریت و جدول پایگاه داده از املای `RefoundRequest` / `orders_refoundrequest` استفاده می‌کنند (به‌جای RefundRequest)، هرچند کلید متنی در نمای سفارش `refunds` نام دارد.
2. **درخواست‌های بازپرداخت بین‌کاربری در fixture**: در هر دو فایل fixture، ۱۹ مورد از ۲۰ رکورد `orders.refoundrequest` به کاربری متفاوت از مالک سفارش ارجاع می‌دهند.
3. **رمز عبور مستندنشده در fixture**: همهٔ ۱۰ کاربر fixture انگلیسی یک هش رمز PBKDF2 مشترک دارند که متن سادهٔ آن مستند نشده است؛ کاربران fixture فارسی علامت رمز غیرقابل‌استفاده `!` دارند. برای ورود از `createsuperuser` یا `changepassword` استفاده کنید.
4. **ورود دستی RAG**: تابع `support/rag.py:load_documents()` هرگز توسط راه‌اندازی Django، نماها، سیگنال‌ها یا فرمان‌های مدیریتی فراخوانی نمی‌شود. در فضای کاری فعلی داده‌های ChromaDB موجود است؛ بازسازی نیازمند فراخوانی دستی و مدیریت شناسه‌های تکراری/وضعیت مجموعه است.
5. **نقص محتوای گارانتی در دانش‌نامه**: متن استخراج‌شده از `docs/policy/warranty_policy.pdf` عملاً همان متن سیاست بازپرداخت با عنوان «Refund Policy — Knowledge Base» است (همان ۵۵۹ کلمه پس از نرمال‌سازی) و شامل شرایط پوشش گارانتی نیست، با وجود اشاره‌های پرامپت عامل به گارانتی.
6. **نقطهٔ پایانی ناقص SSE برای کارکنان**: قالب `templates/support/conversation_detail.html` اتصال `EventSource('/support/dashboard/stream/<conversation_id>/')` را باز می‌کند، اما در `support/urls.py` مسیری برای `stream` تعریف نشده است.
7. **ملاحظات کنترل دسترسی**: نمای `orders.views.orders_detail` سفارش را فقط با `id` بارگذاری می‌کند و به `request.user` محدود نمی‌کند؛ نمای `support.views.chat` نیز تزئین‌گرهای `@login_required` و `@require_POST` ندارد (هرچند جستجوی سفارش را به `request.user` محدود می‌کند). جزئیات در [سفارش‌ها](orders.md) و [عیب‌یابی](troubleshooting.md).
8. **غلط املایی در جستجوی مدیریت**: فیلد `TrackingAdmin.search_fields` در `orders/admin.py` شامل `order__trucking_number` در کنار مسیر درست `order__tracking_number` است؛ جستجو در این بخش مدیریت می‌تواند خطای `FieldError` ایجاد کند.

## پیوندهای مرتبط

- [مستندات انگلیسی](../en/README.md)
- [راهنمای اصلی پروژه](../../README.md)
- فایل‌های PDF سیاست‌ها: [product_faq.pdf](../policy/product_faq.pdf)، [refund_policy.pdf](../policy/refund_policy.pdf)، [warranty_policy.pdf](../policy/warranty_policy.pdf)
