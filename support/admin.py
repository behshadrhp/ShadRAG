from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html
from django.utils.http import urlencode

from support.models import (
    Conversation,
    Message,
    AgentLog,
    MessageRoleType,
    AgentLogEventType,
)


class MessageInline(admin.TabularInline):

    model = Message

    extra = 0

    fields = (
        "role_badge",
        "content",
        "created_at",
    )

    readonly_fields = (
        "role_badge",
        "content",
        "created_at",
    )

    ordering = ("created_at",)

    show_change_link = True

    can_delete = False

    @admin.display(description="Role")
    def role_badge(self, obj):

        styles = {
            MessageRoleType.USER: ("#1d4ed8", "#dbeafe"),
            MessageRoleType.ASSISTANT: ("#166534", "#dcfce7"),
        }

        color, background = styles.get(
            obj.role,
            ("#475569", "#f1f5f9"),
        )

        return format_html(
            '<span style="background:{};color:{};'
            'padding:4px 10px;border-radius:6px;'
            'font-size:12px;font-weight:600;">{}</span>',
            background,
            color,
            obj.get_role_display(),
        )

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class AgentLogInline(admin.TabularInline):

    model = AgentLog

    extra = 0

    fields = (
        "event_type_badge",
        "message",
        "created_at",
    )

    readonly_fields = (
        "event_type_badge",
        "message",
        "created_at",
    )

    ordering = ("created_at",)

    show_change_link = True

    can_delete = False

    @admin.display(description="Event Type")
    def event_type_badge(self, obj):

        styles = {
            AgentLogEventType.SUPPORT: ("#1d4ed8", "#dbeafe"),
            AgentLogEventType.TOOL_CALL: ("#7c3aed", "#ede9fe"),
            AgentLogEventType.TOOL_RESULT: ("#0369a1", "#e0f2fe"),
            AgentLogEventType.MANAGER: ("#9333ea", "#f3e8ff"),
            AgentLogEventType.RISK: ("#991b1b", "#fee2e2"),
            AgentLogEventType.FINAL: ("#166534", "#dcfce7"),
        }

        color, background = styles.get(
            obj.event_type,
            ("#475569", "#f1f5f9"),
        )

        return format_html(
            '<span style="background:{};color:{};'
            'padding:4px 10px;border-radius:6px;'
            'font-size:12px;font-weight:600;">{}</span>',
            background,
            color,
            obj.get_event_type_display(),
        )

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "user",
        "order_link",
        "messages_count",
        "agentlogs_count",
        "created_at",
        "updated_at",
    )

    list_display_links = (
        "id",
        "user",
    )

    list_filter = (
        "created_at",
        "updated_at",
    )

    search_fields = (
        "user__username",
        "user__email",
        "order__tracking_number",
    )

    readonly_fields = (
        "user",
        "order",
        "messages_count",
        "agentlogs_count",
        "created_at",
        "updated_at",
    )

    ordering = ("-created_at",)

    list_per_page = 25

    inlines = (
        MessageInline,
        AgentLogInline,
    )

    fieldsets = (
        ("Conversation Information", {
            "fields": (
                "user",
                "order",
            ),
        }),
        ("Conversation Statistics", {
            "fields": (
                "messages_count",
                "agentlogs_count",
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

    def get_queryset(self, request):

        queryset = super().get_queryset(request)

        return queryset.select_related(
            "user",
            "order",
        ).prefetch_related(
            "messages",
            "agentlogs",
        )

    @admin.display(description="Order")
    def order_link(self, obj):

        url = reverse(
            "admin:orders_order_change",
            args=[obj.order_id],
        )

        return format_html(
            '<a href="{}">{}</a>',
            url,
            obj.order.tracking_number,
        )

    @admin.display(description="Messages")
    def messages_count(self, obj):

        return obj.messages.count()

    @admin.display(description="Agent Logs")
    def agentlogs_count(self, obj):

        return obj.agentlogs.count()

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "conversation_link",
        "role_badge",
        "short_content",
        "created_at",
    )

    list_display_links = (
        "id",
        "short_content",
    )

    list_filter = (
        "role",
        "created_at",
    )

    search_fields = (
        "content",
        "conversation__user__username",
        "conversation__user__email",
        "conversation__order__tracking_number",
    )

    readonly_fields = (
        "conversation",
        "role",
        "content",
        "created_at",
        "updated_at",
    )

    ordering = ("-created_at",)

    list_per_page = 50

    fieldsets = (
        ("Message Information", {
            "fields": (
                "conversation",
                "role",
                "content",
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

    def get_queryset(self, request):

        return super().get_queryset(request).select_related(
            "conversation",
            "conversation__user",
            "conversation__order",
        )

    @admin.display(description="Conversation")
    def conversation_link(self, obj):

        url = reverse(
            "admin:support_conversation_change",
            args=[obj.conversation_id],
        )

        return format_html(
            '<a href="{}">Conversation #{}</a>',
            url,
            obj.conversation_id,
        )

    @admin.display(description="Role", ordering="role")
    def role_badge(self, obj):

        styles = {
            MessageRoleType.USER: ("#1d4ed8", "#dbeafe"),
            MessageRoleType.ASSISTANT: ("#166534", "#dcfce7"),
        }

        color, background = styles.get(
            obj.role,
            ("#475569", "#f1f5f9"),
        )

        return format_html(
            '<span style="background:{};color:{};'
            'padding:4px 10px;border-radius:6px;'
            'font-size:12px;font-weight:600;">{}</span>',
            background,
            color,
            obj.get_role_display(),
        )

    @admin.display(description="Content")
    def short_content(self, obj):

        content = obj.content.replace("\n", " ")

        if len(content) > 100:
            content = content[:100] + "..."

        return content

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


@admin.register(AgentLog)
class AgentLogAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "conversation_link",
        "event_type_badge",
        "short_message",
        "created_at",
    )

    list_display_links = (
        "id",
        "short_message",
    )

    list_filter = (
        "event_type",
        "created_at",
    )

    search_fields = (
        "message",
        "conversation__user__username",
        "conversation__user__email",
        "conversation__order__tracking_number",
    )

    readonly_fields = (
        "conversation",
        "event_type",
        "message",
        "created_at",
        "updated_at",
    )

    ordering = ("-created_at",)

    list_per_page = 50

    fieldsets = (
        ("Agent Event Information", {
            "fields": (
                "conversation",
                "event_type",
                "message",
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

    def get_queryset(self, request):

        return super().get_queryset(request).select_related(
            "conversation",
            "conversation__user",
            "conversation__order",
        )

    @admin.display(description="Conversation")
    def conversation_link(self, obj):

        url = reverse(
            "admin:support_conversation_change",
            args=[obj.conversation_id],
        )

        return format_html(
            '<a href="{}">Conversation #{}</a>',
            url,
            obj.conversation_id,
        )

    @admin.display(description="Event Type", ordering="event_type")
    def event_type_badge(self, obj):

        styles = {
            AgentLogEventType.SUPPORT: ("#1d4ed8", "#dbeafe"),
            AgentLogEventType.TOOL_CALL: ("#7c3aed", "#ede9fe"),
            AgentLogEventType.TOOL_RESULT: ("#0369a1", "#e0f2fe"),
            AgentLogEventType.MANAGER: ("#9333ea", "#f3e8ff"),
            AgentLogEventType.RISK: ("#991b1b", "#fee2e2"),
            AgentLogEventType.FINAL: ("#166534", "#dcfce7"),
        }

        color, background = styles.get(
            obj.event_type,
            ("#475569", "#f1f5f9"),
        )

        return format_html(
            '<span style="background:{};color:{};'
            'padding:4px 10px;border-radius:6px;'
            'font-size:12px;font-weight:600;">{}</span>',
            background,
            color,
            obj.get_event_type_display(),
        )

    @admin.display(description="Message")
    def short_message(self, obj):

        message = obj.message.replace("\n", " ")

        if len(message) > 100:
            message = message[:100] + "..."

        return message

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser
