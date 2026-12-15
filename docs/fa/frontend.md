# رابط کاربری

رابط کاربری ShadRAG از قالب‌های HTML رندرشده در سرور Django با CSS درون‌خطی و JavaScript ساده تشکیل شده است. بیلد Node.js، چارچوب تک‌صفحه‌ای، پوشهٔ CSS/JS ایستا یا کتابخانهٔ کلاینت API وجود ندارد. هفت قالب در پوشهٔ سطح بالای `templates/` قرار دارند که در `core/settings.py` از طریق `TEMPLATES[0]["DIRS"] = ['templates']` پیکربندی شده است.

## معماری قالب‌ها

| قالب | نوع | کاربرد |
|---|---|---|
| `templates/accounts/login.html` | صفحهٔ مستقل | فرم ورود رندرشده توسط `LoginView` جنگو. |
| `templates/home/index.html` | صفحهٔ مستقل | صفحهٔ اصلی عمومی ShadRAG. |
| `templates/orders/order_list.html` | صفحهٔ مستقل | فهرست سفارش‌های مشتری واردشده. |
| `templates/orders/order_detail.html` | صفحهٔ مستقل | جزئیات سفارش، بازپرداخت‌ها و گفتگوی پشتیبانی جاسازی‌شده با `fetch`. |
| `templates/support/dashboard_base.html` | قالب پایه | پوستهٔ داشبورد کارکنان با `block`های `title`، `page_title`، `extra_css`، `content` و `extra_js`؛ نوار کناری/بالا و فرم خروج. |
| `templates/support/dashboard.html` | ارث‌بر از `support/dashboard_base.html` | فهرست گفتگوهای کارکنان. |
| `templates/support/conversation_detail.html` | ارث‌بر از `support/dashboard_base.html` | رونوشت گفتگو و نمایش گزارش فعالیت عامل‌ها؛ شامل کلاینت ناقص SSE. |

ویژگی‌های مشترک تأییدشده در قالب‌ها:

- هر صفحهٔ عمومی/مشتری یک سند HTML خودبسنده (`<!DOCTYPE html>`) با همهٔ CSS در بلوک `<style>` و JavaScript در بلوک‌های `<script>` است. فقط دو صفحهٔ کارکنان از ارث‌بری قالب از طریق `dashboard_base.html` استفاده می‌کنند.
- قالب‌ها با تگ‌های `<link>` خارجی به Google Fonts (`Inter`) و Google Material Symbols Rounded وصل می‌شوند؛ هیچ فایل فونت محلی یا دارایی ایستا در مخزن وجود ندارد. در حالت آفلاین استایل با فونت‌های جای‌گزین کار می‌کند اما بارگذاری آیکون/فونت خارجی به شبکه وابسته است.
- استایل‌ها از متغیرهای CSS مانند `--primary: #5355c9`، `--background: #f8f7fc`، `--surface` و کلاس‌های نشان وضعیت استفاده می‌کنند. قالب‌های `order_list.html` و `order_detail.html` مبلغ را با نماد روپیهٔ هند `₹` پیش از `{{ order.amount }}` نمایش می‌دهند، هرچند مقادیر fixture عمومی و اعشاری‌اند.
- قالب `templates/home/index.html` دستور `{% load static %}` را دارد اما به هیچ فایل ایستایی ارجاع نمی‌دهد؛ در تنظیمات `STATIC_URL = 'static/'` تنظیم شده ولی پوشهٔ فایل‌های ایستا وجود ندارد.
- autoescape جنگو برای متغیرهای قالب فعال است. در `order_detail.html` متن پویای گفتگو با `element.textContent = text` درج می‌شود و از تفسیر HTML پاسخ مدل جلوگیری می‌کند.

### جای‌نگهدارهای تصویر

تصویر واقعی در مخزن وجود ندارد و اسکرین‌شات‌هایی اضافه نشده‌اند. برای دارایی‌های مستندات آینده از جای‌نگهدارهای برچسب‌دار زیر استفاده کنید:

> **جای‌نگهدار اسکرین‌شات — صفحهٔ ورود (`/login/`):** در صورت آماده‌بودن، تصویر کارت ورود ShadRAG را اینجا اضافه کنید.

> **جای‌نگهدار اسکرین‌شات — صفحهٔ اصلی (`/`):** تصویر صفحهٔ اصلی عمومی و کارت‌ها را اینجا اضافه کنید.

> **جای‌نگهدار اسکرین‌شات — فهرست سفارش‌ها (`/orders/`):** تصویر فهرست سفارش‌های مشتری را اینجا اضافه کنید.

> **جای‌نگهدار اسکرین‌شات — جزئیات سفارش و گفتگو (`/orders/<order_id>/`):** تصویر جزئیات سفارش با گفتگوی پشتیبانی باز را اینجا اضافه کنید.

> **جای‌نگهدار اسکرین‌شات — جزئیات گفتگوی کارکنان (`/support/dashboard/<conversation_id>/`):** تصویر رونوشت و پنل فعالیت را اینجا اضافه کنید.

## صفحه‌ها و ناوبری موجود

مسیر کاربر پیاده‌سازی‌شده کمی با جریان عمومی «ورود → خانه → سفارش‌ها» تفاوت دارد زیرا `/` صفحهٔ اصلی عمومی و `/login/` صفحهٔ اختصاصی ورود است:

```text
بازدیدکنندهٔ عمومی
  /  (home/index.html)
   ├─ Sign In -> /login/ -> POST موفق -> /orders/ (LOGIN_REDIRECT_URL)
   ├─ کارت سفارش‌ها -> /orders/ -> login_required به /login/?next=/orders/ هدایت می‌کند
   ├─ کارت Support Dashboard -> /support/dashboard/ -> staff_member_required
   └─ پیوند/مسیر Admin -> /admin/ (بخش مدیریت Django)

مشتری واردشده
  /orders/ -> /orders/<order_id>/ -> پنل گفتگوی Get Support -> POST /support/chat/<order_id>/ -> افزودن پاسخ

کارمند/ابرمدیر
  /login/ یا /admin/login/ -> /support/dashboard/ -> /support/dashboard/<conversation_id>/
```

### صفحهٔ ورود (`/login/` → `templates/accounts/login.html`)

- توسط `auth_views.LoginView(template_name="accounts/login.html")` رندر می‌شود؛ نام مسیر `login`.
- فرم: `method="POST"`، `{% csrf_token %}`، ورودی پنهان `name="next"` با مقدار `value="{{ next|default:'' }}"`، فیلد نام کاربری (`id="username"`, `name="username"`)، فیلد رمز (`id="password"`, `name="password"`, `autocomplete="current-password"`) و دکمهٔ ارسال.
- در صورت درست بودن `form.errors` کادر خطای عمومی («Invalid username or password. Please try again.») و در صورت وجود مقدار `next` بلوک اطلاع‌رسانی `next` را نشان می‌دهد.
- دکمهٔ نمایش/مخفی‌سازی رمز با JavaScript ساده (`id="passwordToggle"`) نوع ورودی را بین `password` و `text` تغییر می‌دهد و آیکون/برچسب را به‌روز می‌کند.
- پیوند بازگشت به خانه: `{% url 'index' %}`.
- هیچ ثبت‌نام، «فراموشی رمز» یا راهنمای دادهٔ ورود نمایشی وجود ندارد.
- در موفقیت بدون `next`، Django به `LOGIN_REDIRECT_URL = "/orders/"` هدایت می‌کند؛ با `next`، نشانی معتبر next دنبال می‌شود.

### صفحهٔ اصلی (`/` → `templates/home/index.html`)

- توسط `core.urls` از طریق `TemplateView.as_view(template_name="home/index.html")` با نام `index` ارائه می‌شود؛ عمومی (بدون نیاز به ورود).
- برند هدر به `{% url 'index' %}` پیوند دارد؛ اگر `user.is_authenticated` درست باشد چیپ کاربر با متن `Welcome back, {{ user.first_name|default:user.username }}` و در غیر این صورت پیوند Sign In به `{% url 'login' %}` نمایش می‌دهد.
- اقدام اصلی: پیوند Sign In برای کاربران ناشناس یا «Open Support Dashboard» به `{% url 'dashboard' %}` برای کاربر واردشده.
- کارت‌های برنامه:
  - کارت Order Management → `{% url 'orders_list' %}` (`/orders/`).
  - کارت Customer Support → `{% url 'dashboard' %}` (`/support/dashboard/`، فقط staff).
- سال فوتر با JavaScript (`new Date()`) و برچسب نسخهٔ `v1.0.0` در متن قالب نمایش داده می‌شود.
- دکمهٔ تم کلاس بدنه را با `document.body.classList.toggle("dark-mode")` تغییر می‌دهد و آیکون را عوض می‌کند؛ اما قالب هیچ قاعدهٔ CSS برای `.dark-mode` ندارد، بنابراین تغییر رنگ قابل مشاهده‌ای ایجاد نمی‌شود. مدیریت `prefers-color-scheme` در کد نیست.
- هیچ واکشی داده با JavaScript وجود ندارد؛ ناوبری با پیوندهای معمولی HTML است.

### فهرست سفارش‌ها (`/orders/` → `templates/orders/order_list.html`)

- نمای `orders.views.orders_list` با `@login_required`؛ نام مسیر `orders_list`.
- برند هدر، فرم خروج (`method="POST"`، `action="{% url 'logout' %}"`، `{% csrf_token %}`) و پیوند خانه.
- خلاصه موارد `{{ orders.count }}` و متن تعداد سفارش با جمع/مفرد را نمایش می‌دهد.
- روی `{% for order in orders %}` حلقه می‌زند و نشان می‌دهد:
  - `order.product_name`، شناسهٔ `order.id`، تاریخ قالب‌بندی‌شدهٔ `order.created_at` (`d M Y`)،
  - `order.carrier` در صورت وجود،
  - `₹{{ order.amount }}`،
  - نشان وضعیت CSS با `class="badge-{{ order.status }}"` و شاخه‌های برچسب/آیکون برای `pending`، `dispatched`، `delivered` و `cancelled`،
  - پیوند جزئیات: `{% url 'order_detail' order.id %}`.
- حالت خالی در صورت نبود سفارش، با پیوند خانه.
- سال فوتر با JavaScript.

### جزئیات سفارش و گفتگو (`/orders/<order_id>/` → `templates/orders/order_detail.html`)

- نمای `orders.views.orders_detail` با `@login_required`؛ نام مسیر `order_detail`.
- هدر: پیوند برند، فرم خروج POST و پیوند بازگشت به `{% url 'orders_list' %}`.
- عنوان صفحه `Order #{{ order.id }} — ShadRAG`؛ کارت سفارش شامل `order.id`، `order.product_name`، نشان وضعیت از `order.status`، `₹{{ order.amount }}` و تاریخ ساخت قالب‌بندی‌شده است.
- کارت تحویل در صورت وجود محتوای `order.carrier`/`order.tracking_number`/`order.delivery` به‌صورت شرطی رندر می‌شود.
- کارت بازپرداخت در صورت `{% if refunds %}`: روی `refunds` (بدون ترتیب صریح در نما) حلقه می‌زند و توضیح، نشان/متن وضعیت و تاریخ درخواست (`refund.created_at`) را نشان می‌دهد.
- کارت راهنما با دکمهٔ «Get Support» که تابع سراسری `showChat()` را صدا می‌زند؛ حالت اولیهٔ گفتگو پنهان است (`chat-box`). تابع `hideChat()` آن را می‌بندد/به کارت راهنما برمی‌گردد.
- پنل گفتگو:
  - همهٔ `previous_messages` را در سمت سرور نمایش می‌دهد: `msg.role == 'user'` → `.customer-message`؛ در غیر این صورت `.agent-message`. اگر پیام قبلی نباشد، حباب خوشامد با نام کوچک کاربر واردشده (یا نام کاربری) و اشاره به سفارش نمایش می‌دهد.
  - ورودی پیام `id="chat-input"` با متن راهنمای «Type your message...»، دکمهٔ ارسال `id="send-btn"` که `sendMessage()` را صدا می‌زند، و کنترل Enter (Shift+Enter برای خط جدید).
  - ثابت‌های JavaScript:

    ```javascript
    const CHAT_URL = "/support/chat/{{ order.id }}/";
    const csrfToken = "{{ csrf_token }}";
    ```

  - تابع `sendMessage()`:
    1. متن ورودی را trim می‌کند و متن خالی را نادیده می‌گیرد.
    2. حباب مشتری را با `appendMessage(message, "customer")` اضافه، ورودی را پاک و ورودی/دکمهٔ ارسال را غیرفعال می‌کند.
    3. با `setTimeout` (حدود ۱ ثانیه) نشانگر انیمیشن `.typing-indicator` را نشان می‌دهد.
    4. با `fetch(CHAT_URL, { method: "POST", headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken }, body: JSON.stringify({ message: message }) })` درخواست می‌فرستد.
    5. JSON را تجزیه می‌کند؛ در `response.ok` مقدار `data.reply` را با `appendMessage(data.reply, "assistant")` در حباب دستیار می‌گذارد؛ در غیر این صورت یا خطا، حباب خطا («Sorry, something went wrong. Please try again.») را به‌صورت حباب سبک دستیار اضافه و `console.error("Chat error:", error)` را ثبت می‌کند.
    6. تایم‌اوت نشانگر تایپ را پاک، نشانگر را حذف، ورودی/دکمه را دوباره فعال و پیام‌ها را به پایین اسکرول می‌کند.
  - تابع `appendMessage(text, sender)` یک div حباب با کلاس `customer-message` برای `sender === "customer"` و `agent-message` در غیر این صورت (از جمله `"assistant"`) می‌سازد و `div.textContent = text` را قرار می‌دهد (کامنت منبع: «Use textContent to prevent HTML injection»).
  - ساخت گفتگو ضمنی است: وقتی گفتگویی وجود ندارد، قالب به شیء conversation نیاز ندارد؛ اولین POST باعث `get_or_create` در `support.views.chat` می‌شود.
- نکته: `orders.views.orders_detail` از `get_object_or_404(Order, id=order_id)` بدون بررسی مالکیت استفاده می‌کند. صفحه هر شناسهٔ سفارش درخواستی را رندر می‌کند؛ POST گفتگو در `support.views.chat` مالکیت را بررسی می‌کند. [سفارش‌ها](orders.md) را ببینید.

### داشبورد پشتیبانی کارکنان (`/support/dashboard/` → `templates/support/dashboard.html`)

- نمای `support.views.dashboard` با `@staff_member_required`؛ نام مسیر `dashboard`.
- از `support/dashboard_base.html` ارث می‌برد؛ بلوک‌های `title` = «Conversations»، `page_title` = «Conversations»، `extra_css`، `content` و `extra_js`.
- قالب پایه (`dashboard_base.html`):
  - پیوند برند در نوار کناری به `{% url 'index' %}`، تنها پیوند ناوبری «Conversations» به `{% url 'dashboard' %}` با بلوک وضعیت فعال، بخش پروفایل کاربر (نام/نام کاربری `request.user` و نشان staff) و فرم خروج POST (`action="{% url 'logout' %}"`, توکن CSRF).
  - توابع JavaScript تغییر نوار کناری موبایل `toggleSidebar()`/`closeSidebar()` و overlay؛ نقطهٔ شکست CSS واکنش‌گرا.
  - نوار بالا با دکمهٔ منوی موبایل و بلوک عنوان صفحه؛ خط فوتر و سال جاری با JavaScript.
- محتوای داشبورد:
  - تعداد کل گفتگوها `{{ conversations.count }}` (قالب `.count` را روی QuerySet صدا می‌زند).
  - جدول گفتگوهای ارسالی نما مرتب‌شده با `-created_at`؛ در هر ردیف: آواتار/حرف اول مشتری، نام مشتری (نام یا نام کاربری)، شناسهٔ سفارش، نام محصول، ستون `Manager Involved` با property `conv.manager_involved`، ستون `Risk Assessed` با `conv.risk_assessed`، نشان وضعیت سفارش، تاریخ ساخت و پیوند به `{% url 'conversation_detail' conv.id %}`.
- صفحه‌بندی، فیلتر، جستجو یا به‌روزرسانی خودکار زنده وجود ندارد؛ نما همهٔ گفتگوها را می‌فرستد (`Conversation.objects.all().order_by("-created_at")`). فراخوانی propertyها در قالب برای هر ردیف پرس‌وجوی جداگانه ایجاد می‌کند (رفتار N+1).

### جزئیات گفتگوی کارکنان (`/support/dashboard/<conversation_id>/` → `templates/support/conversation_detail.html`)

- نمای `support.views.conversation_detail` با `@staff_member_required`؛ نام مسیر `conversation_detail`.
- از `dashboard_base.html` ارث می‌برد؛ بلوک‌های `title` = «Conversation #{{ conversation.id }}»، `page_title` = «Conversation Details»، `extra_css`، `content` و `extra_js`.
- ساختار محتوا:
  - هدر با زمینهٔ مشتری/سفارش و پیوند بازگشت به `{% url 'dashboard' %}`؛ بلوک‌های فراداده/وضعیت گفتگو.
  - پنل رونوشت گفتگو: روی `messages` (بارگذاری‌شده با ترتیب `created_at` در نما) حلقه می‌زند، پیام‌های کاربر و دستیار را در دو سمت با برچسب فرستنده نمایش می‌دهد؛ در نبود پیام متن حالت خالی.
  - پنل فعالیت عامل: روی `agentlogs` (مرتب با `created_at`) حلقه می‌زند؛ متن نشان با `log.get_event_type_display` (کلاس `badge`)، زمان، و مقدار خام `log.message` در ویژگی `data-log-message="{{ log.message }}"` قرار می‌گیرد. JavaScript پیام‌های JSON لاگ را تجزیه و درخت‌های کلید/مقدار ساخت‌یافته با کنترل‌های باز/بسته و نمایش خام رندر می‌کند؛ پیام‌های ساده/جای‌گزین به‌صورت متن نمایش داده می‌شوند. شمارنده‌های پیام و فعالیت نیز به‌روزرسانی می‌شوند.
- **یکپارچگی ناقص SSE**:
  - متغیر `conversationId = {{ conversation.id }}` و قطعه‌کد زیر وجود دارد:

    ```javascript
    const streamURL = `/support/dashboard/stream/${conversationId}/`;
    const source = new EventSource(streamURL);
    ```

  - `source.onmessage` JSON را تجزیه می‌کند و رویدادهای `event.type === "done"` (مخفی‌کردن spinner)، `"user_message"` (افزودن پیام مشتری و سپس نمایش spinner)، `"final"` (رندر گزارش فعالیت و افزودن پیام دستیار با برچسب «Mira») و دیگر رویدادها را با رندر فعالیت و نمایش spinner پردازش می‌کند.
  - `source.onopen` وضعیت را `"Live"` می‌کند؛ `source.onerror` عبارت «SSE connection interrupted.» را در کنسول ثبت، spinner را پنهان، وضعیت را `"Disconnected"` کرده و منبع را می‌بندد.
  - **هیچ مسیر `/support/dashboard/stream/<conversation_id>/` در `support/urls.py` و نمایی در `support/views.py` وجود ندارد.** سرور برای درخواست EventSource پاسخ 404 می‌دهد؛ کلاینت `Disconnected` نشان می‌دهد. رونوشت و گزارش‌های اولیهٔ رندرشده در سرور همچنان دیده می‌شوند و جای‌گزین polling یا دکمهٔ به‌روزرسانی دستی در کد نیست. این یک قابلیت نیمه‌پیاده‌سازی‌شده است و باید به‌عنوان streaming زندهٔ غیرفعال در نظر گرفته شود.
- دسترسی: `@staff_member_required` صفحه را به کاربران با `is_staff=True` (از جمله ابرکاربران) محدود می‌کند. این صفحه رونوشت کامل گفتگو و گزارش‌های عامل (شامل پرامپت‌های سیستمی و داده‌های ابزار) را نمایش می‌دهد؛ داده‌ای مخصوص staff در نظر گرفته شود.

## نحوهٔ رسیدن درخواست‌های رابط کاربری به نماهای بک‌اند

| اقدام رابط کاربری | درخواست HTTP | بک‌اند | نتیجه |
|---|---|---|---|
| باز کردن `/` | GET `/` | `TemplateView("home/index.html")` | HTML صفحهٔ اصلی عمومی |
| ارسال فرم ورود | POST `/login/` | `LoginView` جنگو (`templates/accounts/login.html`) | کوکی نشست + هدایت به `/orders/` یا `next`؛ خطاها فرم را دوباره رندر می‌کنند |
| کلیک خروج | POST `/logout/` | `LogoutView` جنگو | پاک‌شدن نشست، هدایت به `/login/` (`LOGOUT_REDIRECT_URL`) |
| باز کردن سفارش‌ها | GET `/orders/` | `orders.views.orders_list` (`@login_required`) | HTML فهرست سفارش‌های `request.user` |
| باز کردن سفارش | GET `/orders/<order_id>/` | `orders.views.orders_detail` (`@login_required`) | HTML سفارش/بازپرداخت‌ها/پیام‌های قبلی + رابط گفتگو |
| ارسال پیام گفتگو | POST `/support/chat/<order_id>/` (بدنهٔ JSON و `X-CSRFToken`) | `support.views.chat` | ساخت پیام‌ها/گفتگو، اجرای حلقهٔ مدل/ابزار، بازگرداندن JSON `{"reply": "..."}` یا `400 {"error": "empty message"}` |
| باز کردن داشبورد کارکنان | GET `/support/dashboard/` | `support.views.dashboard` (`@staff_member_required`) | HTML جدول گفتگوهای کارکنان |
| باز کردن رونوشت کارکنان | GET `/support/dashboard/<conversation_id>/` | `support.views.conversation_detail` (`@staff_member_required`) | HTML رونوشت + گزارش‌های کارکنان |
| تلاش EventSource برای stream | GET `/support/dashboard/stream/<conversation_id>/` | **مسیر پیاده‌سازی نشده** | 404؛ SSE قطع می‌شود |

### رفتار CSRF و نشست

- میان‌افزار `CsrfViewMiddleware` جنگو در `MIDDLEWARE` فعال است. فرم‌های ورود/خروج `{% csrf_token %}` دارند و `fetch()` گفتگو توکن `{{ csrf_token }}` را در سرآیند `X-CSRFToken` می‌فرستد. نمای `chat` تزئین‌گر `@csrf_exempt` ندارد؛ بنابراین درخواست‌های مرورگر باید توکن معتبر داشته باشند (که با رندر صفحهٔ جزئیات سفارش در یک نشست به دست می‌آید).
- احراز هویت از کوکی نشست Django (`sessionid`) و کوکی CSRF (`csrftoken`) استفاده می‌کند؛ احراز هویت توکنی یا پیکربندی CORS وجود ندارد.
- نمای `support.views.chat` فاقد `@login_required` و `@require_POST` است؛ رابط کاربری فقط از صفحهٔ سفارش محافظت‌شده با ورود POST می‌فرستد، اما اعمال سمت بک‌اند بر جستجوی مالکیت سفارش تکیه دارد و نبود تزئین‌گرها برای فراخوانی‌های ناشناس/GET پاسخ خطا ایجاد می‌کند. [عیب‌یابی](troubleshooting.md) را ببینید.

## مستندات مرتبط

- [معماری](architecture.md) — نمودارهای سرتاسری.
- [سفارش‌ها](orders.md) — نماها، ملاحظات کنترل دسترسی و مدیریت.
- [عامل هوش مصنوعی](ai-agent.md) — آنچه پشت POST گفتگو رخ می‌دهد.
- [عیب‌یابی](troubleshooting.md) — مسائل گفتگو/CSRF/SSE.
