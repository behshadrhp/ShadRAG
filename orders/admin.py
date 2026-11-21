from django.contrib import admin
from django.utils.html import format_html

from orders.models import Product, Order, RefoundRequest


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):

    list_display = (
        "name",
        "category",
        "price",
        "stock_status",
        "in_stock",
        "created_at",
    )

    list_display_links = ("name",)

    list_editable = ("in_stock",)

    list_filter = (
        "category",
        "in_stock",
        "created_at",
    )

    search_fields = (
        "name",
        "category",
        "description",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    ordering = ("-created_at",)

    list_per_page = 25

    fieldsets = (
        ("Product Information", {
            "fields": (
                "name",
                "description",
                "category",
            ),
        }),
        ("Pricing & Inventory", {
            "fields": (
                "price",
                "in_stock",
            ),
        }),
        ("Timestamps", {
            "classes": ("collapse",),
            "fields": (
                "created_at",
                "updated_at",
            ),
        }),
    )

    @admin.display(description="Stock", boolean=True)
    def stock_status(self, obj):
        return obj.in_stock

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "product_name",
        "user",
        "amount",
        "status_badge",
        "trucking_number",
        "created_at",
    )

    list_display_links = (
        "id",
        "product_name",
    )

    list_filter = (
        "status",
        "carrier",
        "created_at",
    )

    search_fields = (
        "product_name",
        "trucking_number",
        "user__username",
        "user__email",
    )

    readonly_fields = (
        "trucking_number",
        "created_at",
        "updated_at",
    )

    autocomplete_fields = (
        "user",
        "product",
    )

    ordering = ("-created_at",)

    list_per_page = 25

    fieldsets = (
        ("Order Information", {
            "fields": (
                "user",
                "product",
                "product_name",
                "amount",
            ),
        }),
        ("Order Status", {
            "fields": (
                "status",
            ),
        }),
        ("Shipping Information", {
            "fields": (
                "trucking_number",
                "carrier",
                "delivery",
            ),
        }),
        ("Timestamps", {
            "classes": ("collapse",),
            "fields": (
                "created_at",
                "updated_at",
            ),
        }),
    )

    @admin.display(description="Status", ordering="status")
    def status_badge(self, obj):

        styles = {
            "pending": ("#92400e", "#fef3c7"),
            "dispatched": ("#1d4ed8", "#dbeafe"),
            "delivered": ("#166534", "#dcfce7"),
            "cancelled": ("#991b1b", "#fee2e2"),
        }

        color, background = styles.get(
            obj.status,
            ("#475569", "#f1f5f9"),
        )

        return format_html(
            '<span style="background:{};color:{};'
            'padding:4px 10px;border-radius:6px;'
            'font-size:12px;font-weight:600;">{}</span>',
            background,
            color,
            obj.get_status_display(),
        )

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


@admin.register(RefoundRequest)
class RefoundRequestAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "user",
        "order",
        "status_badge",
        "created_at",
    )

    list_display_links = ("id",)

    list_filter = (
        "status",
        "created_at",
    )

    search_fields = (
        "user__username",
        "user__email",
        "order__product_name",
        "order__trucking_number",
    )

    readonly_fields = (
        "user",
        "created_at",
        "updated_at",
    )

    ordering = ("-created_at",)

    list_per_page = 25

    fieldsets = (
        ("Request Information", {
            "fields": (
                "user",
                "order",
                "description",
            ),
        }),
        ("Request Status", {
            "fields": (
                "status",
            ),
        }),
        ("Timestamps", {
            "classes": ("collapse",),
            "fields": (
                "created_at",
                "updated_at",
            ),
        }),
    )

    @admin.display(description="Status", ordering="status")
    def status_badge(self, obj):

        styles = {
            "pending": ("#92400e", "#fef3c7"),
            "approved": ("#1d4ed8", "#dbeafe"),
            "delivered": ("#166534", "#dcfce7"),
            "denied": ("#991b1b", "#fee2e2"),
            "cancelled": ("#475569", "#f1f5f9"),
        }

        color, background = styles.get(
            obj.status,
            ("#475569", "#f1f5f9"),
        )

        return format_html(
            '<span style="background:{};color:{};'
            'padding:4px 10px;border-radius:6px;'
            'font-size:12px;font-weight:600;">{}</span>',
            background,
            color,
            obj.get_status_display(),
        )

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser
