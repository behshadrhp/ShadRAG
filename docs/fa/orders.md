# سفارش‌ها

اپ Django به نام `orders` موجودیت‌های کسب‌وکار فروشگاه خیالی تهویه مطبوع را تعریف می‌کند و صفحات سفارش مشتری در کنار پیکربندی بخش مدیریت Django را ارائه می‌دهد. این اپ منطق هوش مصنوعی ندارد؛ ابزارهای عامل در `support/tools.py` این مدل‌ها را مستقیماً از طریق ORM می‌خوانند.

## مدل‌ها و روابط

جدول کامل فیلدها و ستون‌ها در [پایگاه داده](database.md) آمده است. خلاصه:

- **`Product`**: داده‌های کاتالوگ محصول (`name`، `description` اختیاری، `price`، `category`، `in_stock` و زمان‌ها).
- **`Order`**: متعلق به یک `User` (`user`) و به‌صورت اختیاری ارجاع‌دهنده به یک `Product` (`product` به‌صورت nullable با `on_delete=CASCADE`)؛ همچنین نام محصول غیرنرمال‌شده (`product_name`)، مبلغ اعشاری (`amount`)، وضعیت (`status` از نوع `OrderStatusType`: pending/dispatched/delivered/cancelled)، شمارهٔ رهگیری (`tracking_number` با پیش‌فرض تولیدشده توسط `utils.identifiers.random.unique_truck_number_string`)، نشانی تحویل اختیاری (`delivery`) و شرکت حمل (`carrier`) و زمان‌ها.
- **`RefoundRequest`** (در کد با املای «Refound»): متعلق به یک `User` و یک `Order`؛ شامل توضیح اختیاری (`description`)، وضعیت (`status` از نوع `RefoundRequestStatusType`: pending/approved/delivered/denied/cancelled) و زمان‌ها. نام رابطهٔ معکوس روی `Order` مقدار `refound_requests` است.
- **`Tracking`**: متعلق به یک `Order`؛ شامل `status` با ۱۶ گزینهٔ `TrackingStatusType`، موقعیت اختیاری (`location`)، دلیل تأخیر اختیاری (`delay_reason`)، زمان برآوردی تحویل اختیاری (`estimated_delivery`) و زمان‌ها. نام رابطهٔ معکوس روی `Order` مقدار `trackings` است. طرح‌واره چند ردیف برای هر سفارش را مجاز می‌داند.

جزئیات مهم سطح مدل که در کد تأیید شد:

1. **`Order.tracking_number` یکتا نیست**؛ تابع پیش‌فرض از `secrets.randbelow(1_000_000)` استفاده می‌کند و `TRK<YY><MM><6 digits>` برمی‌گرداند، اما برخوردها را بررسی نمی‌کند و `unique=True` وجود ندارد.
2. **هیچ محدودیتی برابری `RefoundRequest.user` با `Order.user` را اجبار نمی‌کند**. نمای `orders.views.orders_detail` مقدار `RefoundRequest.objects.filter(order=order)` را بدون فیلتر کاربر نمایش می‌دهد و ابزار عامل `get_refund_history` درخواست‌های بازپرداخت را فقط با `user_id` فیلتر می‌کند.
3. **`Order.product_name` مستقل از `Order.product.name` است**. در fixtureها ردیف‌هایی وجود دارد که `product_name` آن‌ها همان چیزی است که رابط کاربری و ابزار نمایش می‌دهند؛ ابزار `get_order_details` مقدار `order.product_name` را برمی‌گرداند، نه فیلدهای مدل مرتبط `Product` را.
4. **چند رکورد `Tracking` برای یک سفارش ممکن است**؛ ابزار `support.tools.check_delivery_status` جدیدترین را بر اساس `created_at` انتخاب می‌کند (`order_by("-created_at").first()`).
5. **املای مدل/جدول `RefoundRequest`** (`orders_refoundrequest`) در کد، مهاجرت و مدیریت یکدست است؛ نماها متغیر زمینه‌ای با نام `refunds` را به قالب می‌فرستند.
6. **هیچ `Meta` برای ترتیب‌دهی یا شاخص‌گذاری تعریف نشده است**. نمای `orders_list` از `Order.objects.filter(user=user)` بدون ترتیب صریح استفاده می‌کند؛ بخش‌های مدیریت ترتیب و فیلتر خود را دارند.

## مسیرها و نماها

فایل `orders/urls.py` در مسیر `/orders/` از `core/urls.py` include شده است:

| نشانی | نما | تزئین‌گر | قالب | نام |
|---|---|---|---|---|
| `/orders/` | `orders.views.orders_list` | `@login_required` | `orders/order_list.html` | `orders_list` |
| `/orders/<int:order_id>/` | `orders.views.orders_detail` | `@login_required` | `orders/order_detail.html` | `order_detail` |

### `orders_list(request)`

```python
@login_required
def orders_list(request):
    user = request.user
    orders = Order.objects.filter(user=user)
    context = {"orders": orders}
    return render(request, "orders/order_list.html", context)
```

- فقط سفارش‌های کاربر واردشده را فهرست می‌کند.
- قالب تعداد خلاصه (`orders.count`) و برای هر سفارش کارتی شامل `product_name`، شناسهٔ سفارش، تاریخ ساخت، شرکت حمل، مبلغ با پیشوند نماد `₹`، نشان وضعیت CSS بر اساس `order.status`، پیوند جزئیات سفارش و فرم خروج را نمایش می‌دهد. اگر سفارشی وجود نداشته باشد، پیام حالت خالی رندر می‌شود. [رابط کاربری](frontend.md) را ببینید.

### `orders_detail(request, order_id)`

```python
@login_required
def orders_detail(request, order_id):
    user = request.user
    order = get_object_or_404(Order, id=order_id)
    refunds = RefoundRequest.objects.filter(order=order)

    try:
        conversation = Conversation.objects.get(user=user, order=order)
        previous_messages = conversation.messages.order_by("created_at")
    except Conversation.DoesNotExist:
        conversation = None
        previous_messages = []

    context = {
        "order": order,
        "refunds": refunds,
        "conversation": conversation,
        "previous_messages": previous_messages,
    }
    return render(request, "orders/order_detail.html", context)
```

رفتار و ملاحظات تأییدشده:

- **شکاف کنترل دسترسی**: دستور `order = get_object_or_404(Order, id=order_id)` سفارش را به `request.user` محدود نمی‌کند. هر کاربر واردشده‌ای می‌تواند `/orders/<other_id>/` را باز کند و جزئیات سفارش کاربر دیگر و رکوردهای `RefoundRequest` آن را ببیند (بازپرداخت‌ها فقط با `order` فیلتر می‌شوند، نه کاربر). ارسال گفتگو در مقابل، در `support.views.chat` با `get_object_or_404(Order, id=order_id, user=user)` محدود می‌شود.
- **جستجوی گفتگو**: دستور `Conversation.objects.get(user=user, order=order)` فقط `Conversation.DoesNotExist` را می‌گیرد. اگر برای یک جفت `(user, order)` چند گفتگو وجود داشته باشد (به‌دلیل نبود محدودیت یکتایی در پایگاه داده)، `MultipleObjectsReturned` مدیریت نمی‌شود و صفحهٔ خطا ایجاد می‌شود.
- **پرس‌وجوی بازپرداخت**: ترتیب مشخصی ندارد؛ قالب مستقیماً روی `refunds` حلقه می‌زند.
- **پیام‌های قبلی**: به ترتیب صعودی `created_at` مرتب شده‌اند و در پنل گفتگو نمایش داده می‌شوند تا مشتریان بازگشتی تاریخچه را ببینند.
- **پنل گفتگو**: ابتدا پشت دکمهٔ «Get Support» پنهان است؛ توابع جاوااسکریپت `showChat()` و `hideChat()` آن را تغییر می‌دهند. ارسال پیام، JSON با بدنهٔ `{"message": ...}` را به `/support/chat/{{ order.id }}/` با سرآیند `X-CSRFToken` می‌فرستد و منتظر `{"reply": "..."}` می‌ماند (جزئیات در [رابط کاربری](frontend.md)).

## داده‌های سفارش در دسترس عامل هوش مصنوعی

عامل هوش مصنوعی توابع `orders.views` را صدا نمی‌زند؛ از `support/tools.py` استفاده می‌کند:

- `get_order_details(order_id, user_id)` سفارش را با `Order.objects.get(id=order_id, user_id=user_id)` می‌گیرد و شناسهٔ سفارش، `product_name`، مقدار `amount` به‌صورت رشته، مقدار خام `status`، `carrier`، `tracking_number`، `delivery_address` (از `order.delivery`)، مقدار قالب‌بندی‌شدهٔ `ordered_on` و `days_since_order` را برمی‌گرداند. فیلدهای `Product.price/description/category` را برنمی‌گرداند.
- `get_refund_history(user_id)` ردیف‌های بازپرداخت را با `RefoundRequest.user_id == user_id` و ترتیب `-created_at` برمی‌گرداند و برای هر ردیف `order_id` و `order.product_name` را دارد. چون در fixtureها `user` درخواست با مالک سفارش ناسازگار است، نتایج می‌توانند به سفارش مشتری دیگری در دادهٔ fixture ارجاع دهند.
- `check_delivery_status(tracking_number, user_id)` جدیدترین ردیف رهگیری‌ای را می‌یابد که سفارش آن شمارهٔ رهگیری داده‌شده را دارد و مالک سفارش `user_id` است.

قرارداد کامل ابزارها در [ابزارها](tools.md) آمده است.

## بخش مدیریت Django (`orders/admin.py`)

هر چهار مدل با کلاس‌های سفارشی `ModelAdmin` ثبت شده‌اند. مجوز افزودن/تغییر/حذف به `request.user.is_superuser` نیاز دارد (مشاهده از دسترسی عادی مدیریت پیروی می‌کند). `/admin/` از بخش مدیریت استاندارد Django و ورود آن استفاده می‌کند.

### `ProductAdmin`

- `list_display`: `name`، `category`، `price`، متد سفارشی `stock_status`، `in_stock`، `created_at`.
- `list_display_links`: `name`.
- `list_editable`: `in_stock`.
- `list_filter`: `category`، `in_stock`، `created_at`.
- `search_fields`: `name`، `category`، `description`.
- `readonly_fields`: `created_at`، `updated_at`.
- `ordering`: `-created_at`؛ `list_per_page = 25`.
- Fieldsetها: «Product Information» (`name`، `description`، `category`) و «Pricing & Inventory» (`price`، `in_stock`، زمان‌ها).

### `OrderAdmin`

- `list_display`: `id`، `product_name`، `user`، `amount`، متد سفارشی `status_badge`، `tracking_number`، `created_at`.
- `list_filter`: `status`، `carrier`، `created_at`.
- `search_fields`: `product_name`، `tracking_number`، `user__username`، `user__email`.
- `readonly_fields`: `tracking_number`، `created_at`، `updated_at`.
- `autocomplete_fields`: `user`، `product`.
- Fieldsetها در گروه‌های اطلاعات سفارش، روابط، تحویل/رهگیری و زمان‌ها دسته‌بندی شده‌اند.
- نشان‌های وضعیت از رنگ‌های درون‌خطی عبوری از `format_html` استفاده می‌کنند؛ متدهای کمکی مانند `status_badge` و `product_link` در موارد مربوط از reverse نشانی‌های Django بهره می‌برند.

### `RefoundRequestAdmin`

- `list_display`: `id`، `user`، متد سفارشی `status_badge`، `created_at` (به‌همراه نمایش سفارش مرتبط).
- `list_filter`: `status`، `created_at`.
- `search_fields`: `user__username`، `user__email`، `order__product_name`، `order__tracking_number`.
- `readonly_fields`: `user`، `created_at`، `updated_at`.
- Fieldsetها `order`، `description`، `status` و زمان‌ها را با `user` فقط‌خواندنی نمایش می‌دهند.
- بررسی‌های افزودن/تغییر/حذف مخصوص ابرکاربر.

### `TrackingAdmin`

- `list_display`: `id`، `order_link`، متد سفارشی `status_badge`، `location`، `estimated_delivery`، `created_at`.
- `list_filter`: `status`، `created_at`، `estimated_delivery`.
- `date_hierarchy`: `created_at`.
- `autocomplete_fields`: `order`.
- `search_fields`: `order__tracking_number`، **`order__trucking_number`** (مسیر غلط/نامعتبر)، `order__user__username`، `order__user__email`، `location`، `delay_reason`.
- `get_queryset` از `select_related("order", "order__user")` استفاده می‌کند.
- **اشکال شناخته‌شدهٔ مدیریت**: چون `order__trucking_number` مسیر معتبری به فیلد مدل نیست، ارسال جستجو در بخش مدیریت Tracking می‌تواند هنگام ساخت پرس‌وجوی جستجو در Django خطای `FieldError` ایجاد کند. مسیر درست `order__tracking_number` است که از قبل نیز در فهرست وجود دارد. این کار مستندسازی کد منبع را تغییر نداده است.

## Fixtureهای نمونه

فایل‌ها در پوشهٔ `orders/fixtures/`:

- `orders_fixtures_en.json` — fixture بومی‌سازی‌شدهٔ انگلیسی.
- `orders_fixtures_fa.json` — fixture بومی‌سازی‌شدهٔ فارسی.

هر فایل ۱۶۰ شیء سریال‌شده به این ترتیب نخستین ظهور دارد: `auth.user` (۱۰)، `orders.product` (۳۰)، `orders.order` (۵۰)، `orders.refoundrequest` (۲۰) و `orders.tracking` (۵۰). همهٔ کلیدهای اصلی در این بازه‌های یک‌مبنایی هستند. برچسب‌ها با `app_label` مدل‌ها و قالب fixture جنگو در مخزن تأیید شدند.

### بارگذاری

از ریشهٔ مخزن، پس از `python manage.py migrate`:

```bash
# انگلیسی
python manage.py loaddata orders_fixtures_en.json

# فارسی
python manage.py loaddata orders_fixtures_fa.json
```

نکات:

- Django فایل‌های fixture را در پوشهٔ `fixtures/` اپ `orders` بر اساس نام فایل پیدا می‌کند. مسیر نسبی کامل `orders/fixtures/orders_fixtures_en.json` نیز روی دیسک وجود دارد اگر مسیر صریح را ترجیح می‌دهید.
- **فقط یک فایل** بارگذاری کنید: هر دو برچسب‌های مدل و کلیدهای اصلی یکسان (و نام کاربری یکسان) دارند؛ بارگذاری دوم مجموعهٔ اول را بازنویسی می‌کند.
- اگر می‌خواهید کاربر خودتان در کلید اصلی ۱ بدون برخورد بماند، قبل از `createsuperuser` بارگذاری کنید؛ کاربران fixture کلیدهای ۱ تا ۱۰ را اشغال می‌کنند.
- کاربران fixture ابرکاربر/staff نیستند (`is_superuser=False` و `is_staff=False` برای هر ۱۰ کاربر در هر دو فایل).
- کاربران fixture انگلیسی یک هش رمز PBKDF2 مشترک دارند (`pbkdf2_sha256$1500000$...`)؛ متن سادهٔ رمز در کد یا مستندات نیست. رمزهای کاربران fixture فارسی `"!"` (غیرقابل‌استفاده) هستند. با `python manage.py changepassword <username>` رمز تعیین کنید یا با `createsuperuser` حساب خود را بسازید.

### تفاوت‌های fixture انگلیسی و فارسی

دو fixture از نظر ساختاری یکسان‌اند (کلیدهای اصلی، نام‌های کاربری، ایمیل‌ها، روابط، مبالغ، قیمت‌ها، وضعیت‌ها، شرکت‌های حمل، شماره‌های رهگیری، تاریخ‌ها و نشانی‌های تحویل یکسان). تنها فیلدهای محتوای بومی‌سازی‌شده تفاوت دارند:

| فیلد | رکوردهای متفاوت | جزئیات |
|---|---|---|
| `auth.user.first_name` | ۱۰ | نام‌های فارسی در برابر انگلیسی. |
| `auth.user.last_name` | ۱۰ | نام‌های خانوادگی فارسی در برابر انگلیسی. |
| `auth.user.password` | ۱۰ | انگلیسی: هش رمز مشترک؛ فارسی: علامت غیرقابل‌استفادهٔ `"!"`. |
| `orders.product.name` | ۳۰ | نام محصولات بومی‌سازی‌شده. |
| `orders.product.category` | ۳۰ | دسته‌های بومی‌سازی‌شده. |
| `orders.product.description` | ۳/۳۰ | فقط ۳ توضیح متفاوت‌اند؛ ۲۷ مورد یکسان. |
| `orders.order.product_name` | ۵۰ | نام محصول غیرنرمال‌شدهٔ بومی‌سازی‌شده. |
| `orders.refoundrequest.description` | ۲۰ | توضیحات بازپرداخت بومی‌سازی‌شده. |
| `orders.tracking.location` | ۳۷/۵۰ | موقعیت‌های بومی‌سازی‌شده. |
| `orders.tracking.delay_reason` | ۱/۵۰ | یک دلیل تأخیر متفاوت. |

موارد تأییدشده در هر دو fixture:

- توزیع وضعیت سفارش‌ها: ۲۴ pending، ۹ dispatched، ۱۳ delivered، ۴ cancelled.
- توزیع وضعیت درخواست بازپرداخت: ۶ pending، ۵ approved، ۴ delivered، ۲ denied، ۳ cancelled، در ۱۷ سفارش متمایز.
- **ناسازگاری مالکیت کاربر/سفارش در بازپرداخت‌ها**: ۱۹ مورد از ۲۰ بازپرداخت به کاربری متفاوت از مالک سفارش ارجاع می‌دهند (فقط بازپرداخت با کلید ۱۰ تطابق دارد). این وضعیت در هر دو fixture انگلیسی و فارسی وجود دارد و باید در آزمون ابزارها و سناریوهای نمایشی در نظر گرفته شود.
- سفارش‌های هر کاربر: کاربر ۱=۷، ۲=۵، ۳=۲، ۴=۵، ۵=۳، ۶=۹، ۷=۹، ۸=۳، ۹=۳، ۱۰=۴.
- رکوردهای رهگیری: یکی برای هر سفارش (۵۰ سفارش متمایز) با ۱۰ وضعیت متمایز از ۱۶ گزینه.

## مستندات مرتبط

- [پایگاه داده](database.md) برای انواع کامل فیلدها و مهاجرت‌ها.
- [ابزارها](tools.md) برای رفتار و خروجی‌های خطای ابزارهای سفارش/بازپرداخت/رهگیری.
- [رابط کاربری](frontend.md) برای قالب‌های سفارش و رابط گفتگو.
- [نصب و راه‌اندازی](installation.md) برای بارگذاری fixture در فرایند کامل راه‌اندازی.
