# پایگاه داده

ShadRAG از دو سامانهٔ ذخیره‌سازی جداگانه استفاده می‌کند:

1. **پایگاه دادهٔ رابطه‌ای SQLite3** از طریق ORM جنگو، با پیکربندی `django.db.backends.sqlite3` در `BASE_DIR / "db.sqlite3"`. این پایگاه داده رکوردهای کسب‌وکار، داده‌های احراز هویت، گفتگوها، پیام‌ها و گزارش‌های عامل را نگه می‌دارد.
2. **انبار برداری ChromaDB** ذخیره‌شده در `./chromadb/` که فقط برای دانش‌نامهٔ RAG (مجموعهٔ `shadrag`) استفاده می‌شود و قطعات متن و بردارها را نگه می‌دارد، نه رکوردهای رابطه‌ای کسب‌وکار را.

این سند بر اساس `orders/models.py`، `support/models.py`، فایل‌های مهاجرت، `orders/admin.py`، `support/admin.py`، fixtureها و بررسی فقط‌خواندنی فایل‌های موجود SQLite/Chroma نوشته شده است و عمداً ردیف‌های مشتری یا داده‌های شخصی را بازتولید نمی‌کند.

## نمای کلی طرح‌وارهٔ رابطه‌ای

جدول‌های داخلی Django (ساخته‌شده با مهاجرت‌های استاندارد) شامل موارد زیر هستند:

- `auth_user`، `auth_group`، `auth_permission`، `auth_user_groups`، `auth_user_user_permissions`
- `django_content_type`، `django_migrations`، `django_session`، `django_admin_log`
- `sqlite_sequence`

مدل‌های اپلیکیشن:

- `orders`: `Product`، `Order`، `RefoundRequest`، `Tracking`
- `support`: `Conversation`، `Message`، `AgentLog`

کلیدهای اصلی از نوع خودکار `BigAutoField` جنگو هستند (جدول‌های SQLite کلید اصلی عددی نشان می‌دهند). هیچ مدل اپلیکیشنی `Meta` سفارشی ندارد (بدون ترتیب‌دهی، شاخص، محدودیت یکتایی یا محدودیت پایگاه دادهٔ صریح). کلیدهای خارجی تنها روابط هستند و `on_delete` در همه‌جا `CASCADE` است.

```mermaid
erDiagram
    USER ||--o{ ORDER : "ثبت می‌کند"
    PRODUCT ||--o{ ORDER : "ارجاع اختیاری محصول"
    ORDER ||--o{ REFOUNDREQUEST : "دارد"
    USER ||--o{ REFOUNDREQUEST : "درخواست‌کننده"
    ORDER ||--o{ TRACKING : "دارد"
    USER ||--o{ CONVERSATION : "شروع می‌کند"
    ORDER ||--o{ CONVERSATION : "مربوط به"
    CONVERSATION ||--o{ MESSAGE : "شامل"
    CONVERSATION ||--o{ AGENTLOG : "ثبت می‌کند"

    USER {
        int id PK
        string username
        string password
        bool is_staff
        bool is_superuser
    }
    PRODUCT {
        int id PK
        string name
        text description
        decimal price
        string category
        bool in_stock
        datetime created_at
        datetime updated_at
    }
    ORDER {
        int id PK
        int user_id FK
        int product_id FK "nullable"
        string product_name
        decimal amount
        string status
        string tracking_number
        text delivery
        string carrier
        datetime created_at
        datetime updated_at
    }
    REFOUNDREQUEST {
        int id PK
        int user_id FK
        int order_id FK
        text description
        string status
        datetime created_at
        datetime updated_at
    }
    TRACKING {
        int id PK
        int order_id FK
        string status
        text location
        text delay_reason
        datetime estimated_delivery
        datetime created_at
        datetime updated_at
    }
    CONVERSATION {
        int id PK
        int user_id FK
        int order_id FK
        datetime created_at
        datetime updated_at
    }
    MESSAGE {
        int id PK
        int conversation_id FK
        string role
        text content
        datetime created_at
        datetime updated_at
    }
    AGENTLOG {
        int id PK
        int conversation_id FK
        string event_type
        text message
        datetime created_at
        datetime updated_at
    }
```

موجودیت `USER` مدل کاربر پیش‌فرض Django (`django.contrib.auth.models.User` از طریق `get_user_model()`) را نشان می‌دهد، نه مدل کاربر سفارشی. جزئیات جدول‌های احراز هویت استاندارد Django است.

## مدل‌های اپ `orders` (`orders/models.py`)

### `Product`

| فیلد | نوع فیلد Django | محدودیت/گزینه | توضیح |
|---|---|---|---|
| `id` | `BigAutoField` (کلید اصلی خودکار) | کلید اصلی، غیرnull | پیش‌فرض Django. |
| `name` | `CharField(max_length=255)` | اجباری | در `__str__` برگردانده می‌شود. |
| `description` | `TextField(null=True, blank=True)` | nullable/blank | متن اختیاری. |
| `price` | `DecimalField(max_digits=10, decimal_places=2)` | اجباری | قیمت اعشاری؛ هیچ ابزار عاملی آن را برنمی‌گرداند. |
| `category` | `CharField(max_length=255)` | اجباری | دستهٔ متنی آزاد؛ مقادیر آن در fixture فارسی بومی‌سازی شده‌اند. |
| `in_stock` | `BooleanField(default=True)` | اجباری، پیش‌فرض `True` | در بخش مدیریت به‌صورت درون‌خطی قابل ویرایش. |
| `created_at` | `DateTimeField(auto_now_add=True)` | هنگام ساخت مقدار می‌گیرد | در مدیریت فقط‌خواندنی. |
| `updated_at` | `DateTimeField(auto_now=True)` | هنگام ذخیره به‌روزرسانی می‌شود | در مدیریت فقط‌خواندنی. |

`__str__` مقدار `self.name` را برمی‌گرداند. `Meta`، ترتیب‌دهی یا محدودیت یکتایی وجود ندارد. ابزار جزئیات محصول برای عامل وجود ندارد؛ دادهٔ محصول از طریق `Order.product_name` غیرنرمال‌شده روی سفارش و PDF پرسش‌های متداول محصول در RAG نمایان می‌شود.

### `OrderStatusType` و `Order`

`OrderStatusType(models.TextChoices)`:

| مقدار | برچسب |
|---|---|
| `"pending"` | `"Pending"` |
| `"dispatched"` | `"Dispatched"` |
| `"delivered"` | `"Delivered"` |
| `"cancelled"` | `"Cancelled"` |

| فیلد | نوع فیلد Django | محدودیت/گزینه | توضیح |
|---|---|---|---|
| `id` | کلید اصلی خودکار | — | — |
| `user` | `ForeignKey(User, on_delete=CASCADE, related_name="orders")` | اجباری | رابطهٔ مالک. ابزارهای عامل سفارش‌ها را با `user_id` فیلتر می‌کنند. |
| `product` | `ForeignKey(Product, null=True, blank=True, related_name="orders", on_delete=CASCADE)` | nullable/blank | حذف محصول به سفارش‌ها cascade می‌کند. fixtureها کلید خارجی محصول دارند. |
| `product_name` | `CharField(max_length=255)` | اجباری | نام محصول غیرنرمال‌شده؛ همین فیلد در نماها و ابزارها نمایش داده می‌شود. می‌تواند تکراری باشد یا با `product.name` فرق کند؛ در fixtureها نام‌های محصول تکراری در سفارش‌ها وجود دارد. |
| `amount` | `DecimalField(max_digits=10, decimal_places=2)` | اجباری | ابزار آن را به‌صورت `str(order.amount)` برمی‌گرداند. |
| `status` | `CharField(max_length=25, choices=OrderStatusType.choices, default=OrderStatusType.PENDING)` | اجباری، پیش‌فرض pending | ابزار مقدار خام را برمی‌گرداند؛ رابط کاربری/مدیریت از برچسب نمایشی استفاده می‌کند. |
| `tracking_number` | `CharField(max_length=100, default=unique_truck_number_string)` | اجباری، پیش‌فرض تابع | پیش‌فرض `TRK<YY><MM><6 digits>` می‌سازد؛ با وجود نام سازنده، در سطح مدل/پایگاه داده **یکتا نیست**. مقادیر fixture متمایزند. |
| `delivery` | `TextField(null=True, blank=True)` | nullable/blank | متن نشانی تحویل؛ ابزار آن را با کلید `delivery_address` برمی‌گرداند. |
| `carrier` | `CharField(max_length=255, null=True, blank=True)` | nullable/blank | نام شرکت حمل. |
| `created_at` | `DateTimeField(auto_now_add=True)` | — | برای `ordered_on` و محاسبهٔ مدت زمان از سفارش استفاده می‌شود. |
| `updated_at` | `DateTimeField(auto_now=True)` | — | — |

`__str__` مقدار `self.product_name` را برمی‌گرداند. نام‌های رابطهٔ معکوس: `user.orders`، `product.orders` و همچنین `refound_requests`، `trackings` و `conversations` از مدل‌های مرتبط.

### `RefoundRequestStatusType` و `RefoundRequest`

نام این مدل در کد، مهاجرت، مدیریت و جدول پایگاه داده `orders_refoundrequest` عمداً به‌شکل `RefoundRequest` (با «ou») نوشته شده است. بدون مهاجرت و تغییر کد آن را تغییر نام ندهید؛ در متن مستندات گاهی به معنای «درخواست بازپرداخت» از آن یاد می‌شود.

`RefoundRequestStatusType(models.TextChoices)`:

| مقدار | برچسب |
|---|---|
| `"pending"` | `"Pending"` |
| `"approved"` | `"Approved"` |
| `"delivered"` | `"Delivered"` |
| `"denied"` | `"Denied"` |
| `"cancelled"` | `"Cancelled"` |

توجه: `"delivered"` در این طرح‌واره یک گزینهٔ معتبر برای وضعیت درخواست بازپرداخت است و به وضعیت سفارش محدود نیست.

| فیلد | نوع فیلد Django | محدودیت/گزینه | توضیح |
|---|---|---|---|
| `id` | کلید اصلی خودکار | — | — |
| `user` | `ForeignKey(User, on_delete=CASCADE, related_name="refound_requests")` | اجباری | درخواست‌کنندهٔ موردنظر؛ **برابر بودن آن با `order.user` اجبار نشده است**. |
| `order` | `ForeignKey(Order, on_delete=CASCADE, related_name="refound_requests")` | اجباری | سفارش مرتبط. |
| `description` | `TextField(null=True, blank=True)` | nullable/blank | توضیح متنی آزاد درخواست. |
| `status` | `CharField(max_length=25, choices=RefoundRequestStatusType.choices, default=RefoundRequestStatusType.PENDING)` | اجباری، پیش‌فرض pending | fixtureها هر پنج وضعیت را دارند. |
| `created_at` | `DateTimeField(auto_now_add=True)` | — | برای `requested_on` و بازهٔ ۹۰ روزهٔ ریسک استفاده می‌شود. |
| `updated_at` | `DateTimeField(auto_now=True)` | — | — |

`__str__` عبارت `"Refound for Order #<order.id>"` را برمی‌گرداند. در مدیریت Django فیلد `user` فقط‌خواندنی است.

**مشاهدهٔ یکپارچگی داده در fixture**: در هر دو فایل `orders_fixtures_en.json` و `orders_fixtures_fa.json`، ۱۹ مورد از ۲۰ رکورد `orders.refoundrequest` به کاربری با کلید اصلی متفاوت از کاربر مالک سفارش ارجاع می‌دهند (فقط درخواست بازپرداخت با کلید ۱۰ با مالک سفارش یکی است). طرح‌واره این وضعیت را مجاز می‌داند و تابع `get_refund_history(user_id)` فقط بر اساس `RefoundRequest.user_id` فیلتر می‌کند و همزمان فیلدهای `order` را انتخاب می‌کند. در نتیجه نتیجهٔ ابزار تاریخچهٔ بازپرداخت یک مشتری fixture می‌تواند شامل رکوردهای بازپرداخت متصل به سفارش کاربر دیگری باشد. این یک محدودیت پرس‌وجوی ابزار و دادهٔ fixtureها است، نه محدودیت پایگاه داده.

### `TrackingStatusType` و `Tracking`

`TrackingStatusType(models.TextChoices)` شانزده وضعیت دارد:

| مقدار | برچسب | مقدار | برچسب |
|---|---|---|---|
| `"unknown"` | `"Unknown"` | `"at_origin"` | `"At Origin"` |
| `"registered"` | `"Registered"` | `"at_sorting_center"` | `"At Sorting Center"` |
| `"picked_up"` | `"Picked Up"` | `"departed_facility"` | `"Departed Facility"` |
| `"in_transit"` | `"In Transit"` | `"arrived_at_destination"` | `"Arrived At Destination"` |
| `"out_for_delivery"` | `"Out For Delivery"` | `"delivery_attempted"` | `"Delivery Attempted"` |
| `"delayed"` | `"Delayed"` | `"exception"` | `"Exception"` |
| `"available_for_pickup"` | `"Available For Pickup"` | `"delivered"` | `"Delivered"` |
| `"returned"` | `"Returned"` | `"cancelled"` | `"Cancelled"` |

| فیلد | نوع فیلد Django | محدودیت/گزینه | توضیح |
|---|---|---|---|
| `id` | کلید اصلی خودکار | — | — |
| `order` | `ForeignKey(Order, on_delete=CASCADE, related_name="trackings")` | اجباری | چند ردیف رهگیری برای هر سفارش مجاز است (بدون محدودیت یکتایی)؛ ابزار جدیدترین را بر اساس `-created_at` انتخاب می‌کند. |
| `status` | `CharField(max_length=25, choices=TrackingStatusType.choices, default=TrackingStatusType.UNKNOWN)` | اجباری، پیش‌فرض unknown | ابزار مقدار خام را برمی‌گرداند، نه برچسب نمایشی را. |
| `location` | `TextField(null=True, blank=True)` | nullable/blank | متن آخرین موقعیت شناخته‌شده. |
| `delay_reason` | `TextField(null=True, blank=True)` | nullable/blank | متن توضیح تأخیر. |
| `estimated_delivery` | `DateTimeField(null=True, blank=True)` | nullable/blank | زمان برآوردی تحویل. |
| `created_at` | `DateTimeField(auto_now_add=True)` | — | مقدار `last_update` ابزار بر اساس زمان ساخت همین ردیف به‌صورت `"N days ago"` است، نه یک ستون زمان رویداد جداگانه. |
| `updated_at` | `DateTimeField(auto_now=True)` | — | — |

`__str__` مقدار `f"({self.status}) #{self.order.tracking_number}"` را برمی‌گرداند. مدل تاریخچهٔ `TrackingEvent` جداگانه وجود ندارد؛ به‌روزرسانی رهگیری می‌تواند ایجاد ردیف جدید `Tracking` یا ویرایش ردیف موجود باشد، هرچند رابط کاربری/ابزار فقط داده می‌خواند و هیچ ابزاری رکورد رهگیری نمی‌نویسد.

## مدل‌های اپ `support` (`support/models.py`)

### `Conversation`

| فیلد | نوع فیلد Django | محدودیت/گزینه | توضیح |
|---|---|---|---|
| `id` | کلید اصلی خودکار | — | — |
| `user` | `ForeignKey(User, on_delete=CASCADE, related_name="conversations")` | اجباری | مالک گفتگو. |
| `order` | `ForeignKey(Order, on_delete=CASCADE, related_name="conversations")` | اجباری | سفارشی که گفتگو دربارهٔ آن است. |
| `created_at` | `DateTimeField(auto_now_add=True)` | — | داشبورد کارکنان بر اساس `-created_at` مرتب می‌کند. |
| `updated_at` | `DateTimeField(auto_now=True)` | — | — |

هیچ **محدودیت یکتایی** روی `(user, order)` وجود ندارد. کد برنامه حداکثر یک گفتگو برای هر user/order فرض می‌کند:

- `support.views.chat` از `Conversation.objects.get_or_create(user=user, order=order)` استفاده می‌کند.
- `orders.views.orders_detail` از `Conversation.objects.get(user=user, order=order)` استفاده می‌کند و فقط `DoesNotExist` را می‌گیرد. اگر گفتگوهای تکراری ساخته شوند (مثلاً همزمانی، ساخت دستی در مدیریت یا ورود داده)، `get()` می‌تواند `MultipleObjectsReturned` بدهد و صفحهٔ جزئیات سفارش خطا کند؛ `get_or_create` نیز در صورت وجود تکراری‌ها می‌تواند `MultipleObjectsReturned` بدهد.

ویژگی‌ها (propertyها، نه فیلد پایگاه داده):

- `manager_involved`: مقدار `self.agentlogs.filter(event_type=AgentLogEventType.MANAGER).exists()` را برمی‌گرداند.
- `risk_assessed`: مقدار `self.agentlogs.filter(event_type=AgentLogEventType.RISK).exists()` را برمی‌گرداند.

`__str__` مقدار `f"Conversation #{self.id} - {self.user.username} / Order #{self.order.tracking_number}"` را برمی‌گرداند.

### `MessageRoleType` و `Message`

`MessageRoleType(models.TextChoices)`:

| مقدار | برچسب |
|---|---|
| `"user"` | `"User"` |
| `"assistant"` | `"Assistant"` |

| فیلد | نوع فیلد Django | محدودیت/گزینه | توضیح |
|---|---|---|---|
| `id` | کلید اصلی خودکار | — | — |
| `conversation` | `ForeignKey(Conversation, on_delete=CASCADE, related_name="messages")` | اجباری | گفتگوی والد. |
| `role` | `CharField(max_length=10, choices=MessageRoleType.choices)` | اجباری | فقط `user` و `assistant` ذخیره می‌شوند. فراخوانی/نتیجهٔ ابزار اینجا ذخیره نمی‌شود. |
| `content` | `TextField()` | اجباری | متن پیام. |
| `created_at` | `DateTimeField(auto_now_add=True)` | — | هنگام بارگذاری به ترتیب صعودی مرتب می‌شود. |
| `updated_at` | `DateTimeField(auto_now=True)` | — | — |

`__str__` مقدار `f"{self.role}: {self.content[:50]}"` را برمی‌گرداند.

### `AgentLogEventType` و `AgentLog`

`AgentLogEventType(models.TextChoices)`:

| مقدار | برچسب |
|---|---|
| `"support"` | `"Support Agent"` |
| `"tool_call"` | `"Tool Call"` |
| `"tool_result"` | `"Tool Result"` |
| `"manager"` | `"Manager Agent"` |
| `"risk"` | `"Risk Agent"` |
| `"final"` | `"Final Reply"` |

| فیلد | نوع فیلد Django | محدودیت/گزینه | توضیح |
|---|---|---|---|
| `id` | کلید اصلی خودکار | — | — |
| `conversation` | `ForeignKey(Conversation, on_delete=CASCADE, related_name="agentlogs")` | اجباری | گفتگوی والد. |
| `event_type` | `CharField(max_length=25, choices=AgentLogEventType.choices)` | اجباری | مقادیر بالا. |
| `message` | `TextField()` | اجباری | معمولاً متن JSON تولیدشده توسط توابع گزارش‌گیری یا رشته‌های ساده؛ شامل پرامپت کامل، پاسخ مدل، داده‌های ابزار و متن نهایی/جایگزین است. |
| `created_at` | `DateTimeField(auto_now_add=True)` | — | در نمای گفتگوی کارکنان به ترتیب صعودی مرتب می‌شود. |
| `updated_at` | `DateTimeField(auto_now=True)` | — | — |

`__str__` مقدار `f"[{self.get_event_type_display()}] Conversation #{self.conversation.id}"` را برمی‌گرداند. `AgentLog` از سمت کد برنامه فقط افزودنی است؛ `AgentLogAdmin` آن را برای staff فقط‌خواندنی می‌کند (`has_change_permission` مقدار `is_staff` را برمی‌گرداند، fieldsetها فیلدها را فقط‌خواندنی می‌کنند و مجوز افزودن غیرفعال است). گزارش‌ها ممکن است محتوای شخصی مکالمه را داشته باشند؛ دسترسی باید به staff محدود شود.

## مهاجرت‌ها

| مهاجرت | تولیدکننده | محتوا |
|---|---|---|
| `orders/migrations/0001_initial.py` | Django 6.1.3 در 2026-12-06 06:35 | `Product`، `Order`، `RefoundRequest` و `Tracking` با همهٔ فیلدها و روابط FK؛ وابسته به `settings.AUTH_USER_MODEL`. |
| `support/migrations/0001_initial.py` | Django 6.1.3 در 2026-12-06 06:35 | `Conversation`، `AgentLog` و `Message`؛ وابسته به `orders.0001_initial` و مدل کاربر قابل‌جایگزینی. |

مهاجرت دیگری در مخزن وجود ندارد. اعمال مهاجرت‌ها جدول‌ها و شاخص‌های SQLite را می‌سازد:

```bash
python manage.py migrate
python manage.py showmigrations
```

در پایگاه دادهٔ SQLite بررسی‌شده به‌صورت فقط‌خواندنی، جدول `django_migrations` شامل ۲۰ ردیف مهاجرت اعمال‌شده است و همهٔ جدول‌های اپلیکیشن وجود دارند. چون `db.sqlite3` در `.gitignore` نادیده گرفته می‌شود، یک clone تمیز هنگام اجرای مهاجرت‌ها فایل SQLite جدیدی می‌سازد.

## Fixtureها

هر دو fixture در پوشهٔ `orders/fixtures/` هستند:

- `orders_fixtures_en.json`
- `orders_fixtures_fa.json`

ساختار تأییدشده برای هر دو فایل:

| برچسب مدل | تعداد | بازهٔ کلید اصلی |
|---|---|---|
| `auth.user` | ۱۰ | ۱ تا ۱۰ |
| `orders.product` | ۳۰ | ۱ تا ۳۰ |
| `orders.order` | ۵۰ | ۱ تا ۵۰ |
| `orders.refoundrequest` | ۲۰ | ۱ تا ۲۰ |
| `orders.tracking` | ۵۰ | ۱ تا ۵۰ |

همهٔ ارجاع‌های fixtureها معتبرند: هر سفارش به کاربر و محصول معتبر (یا محصول null) ارجاع می‌دهد، هر بازپرداخت به سفارش موجود ارجاع می‌دهد و هر ردیف رهگیری به سفارش موجود متصل است. هیچ جفت کلید اصلی تکراری در هیچ‌یک از فایل‌ها وجود ندارد و شماره‌های رهگیری سفارش‌ها در هر فایل متمایزند. با این حال، همان‌طور که گفته شد ۱۹/۲۰ بازپرداخت به کاربری متفاوت از مالک سفارش ارجاع می‌دهند.

### دستورهای بارگذاری و هشدارها

```bash
# فقط یکی را انتخاب کنید
python manage.py loaddata orders_fixtures_en.json
# یا
python manage.py loaddata orders_fixtures_fa.json
```

- هر دو فایل همان کلیدهای اصلی و برچسب‌های مدل را دارند؛ بارگذاری هر دو رکوردها را بازنویسی می‌کند نه اینکه مجموعهٔ دومی اضافه کند. هر دو را بدون توجه بارگذاری نکنید.
- اگر حفظ شناسه‌های کاربران ۱ تا ۱۰ اهمیت دارد، fixture را **پیش از** ساخت ابرکاربر خود بارگذاری کنید؛ در غیر این صورت `auth.user` با کلید ۱ از fixture می‌تواند حساب ابرکاربر اول شما را بازنویسی کند (از جمله `is_superuser=False`).
- کاربران fixture انگلیسی یک رشتهٔ هش PBKDF2 از پیش محاسبه‌شدهٔ مشترک دارند (هر ۱۰ رکورد یک هش دارند) و متن سادهٔ رمز در هیچ جای مخزن مستند نشده است. کاربران fixture فارسی مقدار رمز `"!"` (رمز غیرقابل‌استفادهٔ Django) دارند و تا تعیین رمز نمی‌توانند وارد شوند.
- از `python manage.py changepassword <username>` استفاده کنید یا با `python manage.py createsuperuser` ابرکاربر خود را بسازید.
- بارگذاری fixture مستقل از ChromaDB است و فقط جدول‌های auth/orders در SQLite را تغییر می‌دهد.

### تفاوت fixture انگلیسی و فارسی

هر دو fixture کلیدها، شناسه‌ها، نام‌های کاربری، ایمیل‌ها، تاریخ‌ها، مبالغ/قیمت‌ها، وضعیت‌ها، شرکت‌های حمل، شماره‌های رهگیری و ارجاع‌های رابطه‌ای یکسان دارند. تفاوت‌ها فقط در فیلدهای متنی بومی‌سازی‌شده است:

| مدل.فیلد | تعداد رکوردهای متفاوت | محتوای بومی‌سازی |
|---|---|---|
| `auth.user.first_name` | ۱۰/۱۰ | نام‌های کوچک انگلیسی در برابر فارسی. |
| `auth.user.last_name` | ۱۰/۱۰ | نام‌های خانوادگی انگلیسی در برابر فارسی. |
| `auth.user.password` | ۱۰/۱۰ | انگلیسی: هش مشترک PBKDF2؛ فارسی: علامت غیرقابل‌استفادهٔ `"!"`. |
| `orders.product.name` | ۳۰/۳۰ | ترجمهٔ نام محصولات. |
| `orders.product.category` | ۳۰/۳۰ | ترجمهٔ دسته‌ها. |
| `orders.product.description` | ۳/۳۰ | سه توضیح متفاوت (بقیه یکسان). |
| `orders.order.product_name` | ۵۰/۵۰ | ترجمهٔ نام محصول غیرنرمال‌شده. |
| `orders.refoundrequest.description` | ۲۰/۲۰ | ترجمهٔ توضیحات بازپرداخت. |
| `orders.tracking.location` | ۳۷/۵۰ | ترجمهٔ موقعیت‌های رهگیری. |
| `orders.tracking.delay_reason` | ۱/۵۰ | یک دلیل تأخیر ترجمه‌شده. |

توجه: `orders.order.delivery` در fixtureهای انگلیسی و فارسی بررسی‌شده یکسان است؛ همچنین `orders.order.carrier`، `orders.order.status`، `orders.order.amount` و همهٔ زمان‌ها و کلیدهای خارجی محصول/سفارش/بازپرداخت/رهگیری یکسان‌اند.

## پایگاه دادهٔ رابطه‌ای در برابر پایگاه دادهٔ برداری

| جنبه | پایگاه دادهٔ رابطه‌ای SQLite | انبار برداری ChromaDB |
|---|---|---|
| مکان | `db.sqlite3` در ریشهٔ پروژه (`BASE_DIR`) | `./chromadb/` نسبت به پوشهٔ کاری |
| مدیریت‌کننده | ORM/مهاجرت‌های جنگو | `chromadb.PersistentClient` در `support/rag.py` هنگام import ماژول |
| داده | کاربران، محصولات، سفارش‌ها، بازپرداخت‌ها، رهگیری‌ها، گفتگوها، پیام‌ها، گزارش عامل‌ها و جدول‌های auth/admin/session جنگو | قطعات و بردارهای دانش‌نامه در مجموعهٔ `shadrag` |
| سبک پرس‌وجو | فیلترهای ساخت‌یافتهٔ ORM، کلیدهای خارجی، خواندن مرتب | پرس‌وجوی شباهت برداری `collection.query(query_texts=[query], n_results=3)` |
| منبع حقیقت | وضعیت برنامه و رکوردهای گفتگو/گزارش | تولیدشده از `docs/policy/*.pdf` با `load_documents()` دستی |
| رفتار نوشتن | مهاجرت‌ها، بارگذاری fixture، نماهای وب، نوشتن گزارش عامل، ویرایش‌های مدیریت | فقط `load_documents()` از طریق `collection.add` (بدون نوشتن خودکار هنگام گفتگو) |
| وضعیت فضای کاری بررسی‌شده | جدول‌های استاندارد جنگو + داده‌های نمونه و گفتگوها/گزارش‌های زمان اجرا | مجموعهٔ `shadrag`، بعد ۳۸۴، ۱۲ رکورد برداری (`*_pdf_0` تا `*_pdf_3`) |
| ملاحظهٔ حریم خصوصی | شامل داده‌های auth و مکالمه؛ گزارش‌ها و پروفایل‌ها فقط staff/مدیریت | فقط متن سیاست‌های شرکت خیالی، نه رکورد مشتری |

## نکات عملیاتی مرتبط با پایگاه داده

- `db.sqlite3` در `.gitignore` (`*.sqlite3`) نادیده گرفته می‌شود؛ برای راه‌اندازی به پایگاه دادهٔ ثبت‌شده تکیه نکنید و مهاجرت‌ها را اجرا و یک fixture بارگذاری کنید.
- فایل‌های SQLite یا ChromaDB را برای مستندسازی یا کار عادی دستی ویرایش نکنید. از ORM/مدیریت جنگو و تابع مستند RAG استفاده کنید.
- کد پشتیبان‌گیری/چرخش پایگاه داده وجود ندارد و کار پاک‌سازی برای `AgentLog`های انباشته (که پرامپت/تاریخچهٔ کامل را نگه می‌دارند) پیاده‌سازی نشده است.
- دیکشنری `MAILERS` در `core/settings.py` تنظیم استاندارد ایمیل Django نیست و با پایگاه داده یا هیچ قابلیت ایمیل پیاده‌سازی‌شده‌ای تعامل ندارد.
