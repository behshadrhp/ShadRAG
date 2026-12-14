
import json

from django.contrib import admin
from django.db.models import Count, Max
from django.urls import reverse, NoReverseMatch
from django.utils.html import format_html

from support.models import (
    Conversation,
    Message,
    AgentLog,
    MessageRoleType,
    AgentLogEventType,
)


# ============================================================
# SHARED ADMIN HELPERS
# ============================================================

EVENT_STYLES = {
    AgentLogEventType.SUPPORT: ("#1d4ed8", "#dbeafe"),
    AgentLogEventType.TOOL_CALL: ("#7c3aed", "#ede9fe"),
    AgentLogEventType.TOOL_RESULT: ("#0369a1", "#e0f2fe"),
    AgentLogEventType.MANAGER: ("#9333ea", "#f3e8ff"),
    AgentLogEventType.RISK: ("#b45309", "#fef3c7"),
    AgentLogEventType.FINAL: ("#15803d", "#dcfce7"),
}

ROLE_STYLES = {
    MessageRoleType.USER: ("#1d4ed8", "#dbeafe"),
    MessageRoleType.ASSISTANT: ("#15803d", "#dcfce7"),
}

DEFAULT_STYLE = ("#475569", "#f1f5f9")


def make_badge(label, color, background):
    return format_html(
        '<span style="display:inline-block; padding:4px 9px; '
        'border-radius:7px; color:{}; background:{}; '
        'font-size:11px; font-weight:700; white-space:nowrap;">{}</span>',
        color,
        background,
        label,
    )


def compact_text(value, limit=120):
    value = str(value or "").replace("\r", " ").replace("\n", " ")
    return value if len(value) <= limit else value[:limit].rstrip() + "…"


def parse_json_content(value):
    """
    Parse JSON content safely.

    Returns:
        (is_json, parsed_payload, formatted_text)
    """
    raw_value = str(value or "")

    try:
        payload = json.loads(raw_value)
    except (TypeError, ValueError):
        return False, None, raw_value

    formatted = json.dumps(
        payload,
        ensure_ascii=False,
        indent=2,
        default=str,
    )

    return True, payload, formatted


def parse_log_message(message):
    """
    Parse AgentLog messages.

    Supports:
        - JSON objects
        - JSON arrays
        - JSON strings and scalar values
        - Plain text
        - Invalid JSON

    Returns:
        (is_json, payload, event_name, formatted_text)
    """
    is_json, payload, formatted = parse_json_content(message)

    if not is_json:
        return False, None, "Plain Text", formatted

    if isinstance(payload, dict):
        event_name = (
            payload.get("event")
            or payload.get("event_name")
            or payload.get("name")
            or "JSON Event"
        )
    elif isinstance(payload, list):
        event_name = "JSON Array"
    else:
        event_name = "JSON"

    return True, payload, str(event_name), formatted


def render_code_block(content, max_height=None):
    """
    Render escaped content inside a readable code block.
    """
    max_height_style = (
        f"max-height:{max_height}px; overflow:auto;"
        if max_height
        else ""
    )

    return format_html(
        '<pre style="'
        'white-space:pre-wrap; '
        'overflow-wrap:anywhere; '
        'word-break:break-word; '
        'background:#111827; '
        'color:#e5e7eb; '
        'padding:16px; '
        'border-radius:9px; '
        'line-height:1.7; '
        'font-size:12px; '
        'font-family:ui-monospace, SFMono-Regular, Menlo, monospace; '
        'direction:ltr; '
        'text-align:left; '
        'margin:0; '
        '{}'
        '">{}</pre>',
        max_height_style,
        content,
    )


def render_json_or_text(value, max_height=None):
    """
    Render JSON with indentation or display plain text.
    """
    is_json, _, formatted = parse_json_content(value)

    return format_html(
        '<div style="direction:ltr; text-align:left;">'
        '<div style="margin-bottom:8px;">{}</div>'
        '{}'
        '</div>',
        make_badge(
            "JSON" if is_json else "Plain Text",
            "#0369a1" if is_json else "#475569",
            "#e0f2fe" if is_json else "#f1f5f9",
        ),
        render_code_block(formatted, max_height),
    )


def conversation_admin_url(conversation_id):
    return reverse(
        "admin:support_conversation_change",
        args=[conversation_id],
    )


def get_conversation_link(conversation_id, label=None):
    if not conversation_id:
        return "—"

    return format_html(
        '<a href="{}">{}</a>',
        conversation_admin_url(conversation_id),
        label or f"Conversation #{conversation_id}",
    )


# ============================================================
# MESSAGE INLINE
# ============================================================

class MessageInline(admin.TabularInline):
    model = Message
    extra = 0
    can_delete = False
    show_change_link = True
    ordering = ("created_at",)
    classes = ("collapse",)

    fields = (
        "role_badge",
        "content_preview",
        "created_at",
    )

    readonly_fields = fields

    @admin.display(description="Role")
    def role_badge(self, obj):
        color, background = ROLE_STYLES.get(
            obj.role,
            DEFAULT_STYLE,
        )

        return make_badge(
            obj.get_role_display(),
            color,
            background,
        )

    @admin.display(description="Message Content")
    def content_preview(self, obj):
        is_json, _, formatted = parse_json_content(obj.content)

        preview = compact_text(formatted, 500)

        return format_html(
            '<div style="'
            'white-space:pre-wrap; '
            'overflow-wrap:anywhere; '
            'max-width:850px; '
            'min-width:250px; '
            'line-height:1.7; '
            'font-family:monospace; '
            'font-size:11px; '
            'direction:ltr; '
            'text-align:left;'
            '">'
            '<span style="margin-right:8px;">{}</span>'
            '{}'
            '</div>',
            make_badge(
                "JSON" if is_json else "TEXT",
                "#0369a1" if is_json else "#475569",
                "#e0f2fe" if is_json else "#f1f5f9",
            ),
            preview,
        )

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


# ============================================================
# AGENT LOG INLINE - CONVERSATION TIMELINE
# ============================================================

class AgentLogInline(admin.TabularInline):
    model = AgentLog
    extra = 0
    can_delete = False
    show_change_link = True
    ordering = ("created_at",)
    classes = ("collapse",)

    fields = (
        "event_type_badge",
        "event_name",
        "message_preview",
        "created_at",
    )

    readonly_fields = fields

    @admin.display(description="Event Type")
    def event_type_badge(self, obj):
        color, background = EVENT_STYLES.get(
            obj.event_type,
            DEFAULT_STYLE,
        )

        return make_badge(
            obj.get_event_type_display(),
            color,
            background,
        )

    @admin.display(description="Event Name")
    def event_name(self, obj):
        _, _, event_name, _ = parse_log_message(obj.message)
        return event_name

    @admin.display(description="Event Details")
    def message_preview(self, obj):
        is_json, _, event_name, formatted = parse_log_message(
            obj.message
        )

        return format_html(
            '<div style="'
            'max-width:900px; '
            'max-height:130px; '
            'overflow:auto; '
            'white-space:pre-wrap; '
            'overflow-wrap:anywhere; '
            'line-height:1.6; '
            'font-family:monospace; '
            'font-size:11px; '
            'direction:ltr; '
            'text-align:left;'
            '">'
            '<div style="margin-bottom:5px;">'
            '{} {}'
            '</div>'
            '{}'
            '</div>',
            make_badge(
                "JSON" if is_json else "TEXT",
                "#0369a1" if is_json else "#475569",
                "#e0f2fe" if is_json else "#f1f5f9",
            ),
            event_name,
            compact_text(formatted, 700),
        )

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


# ============================================================
# CONVERSATION ADMIN
# ============================================================

@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "user",
        "order_link",
        "messages_count",
        "agentlogs_count",
        "last_agent_event",
        "created_at",
        "updated_at",
    )

    list_display_links = ("id", "user")

    list_filter = (
        "created_at",
        "updated_at",
    )

    search_fields = (
        "user__username",
        "user__email",
        "order__tracking_number",
        "messages__content",
        "agentlogs__message",
    )

    readonly_fields = (
        "user",
        "order",
        "messages_count",
        "agentlogs_count",
        "last_agent_event",
        "created_at",
        "updated_at",
    )

    ordering = ("-updated_at",)
    list_per_page = 25
    date_hierarchy = "created_at"

    inlines = (
        MessageInline,
        AgentLogInline,
    )

    fieldsets = (
        (
            "Conversation Information",
            {
                "fields": (
                    "user",
                    "order",
                ),
            },
        ),
        (
            "Statistics & Activity",
            {
                "fields": (
                    "messages_count",
                    "agentlogs_count",
                    "last_agent_event",
                ),
            },
        ),
        (
            "Timestamps",
            {
                "classes": ("collapse",),
                "fields": (
                    "created_at",
                    "updated_at",
                ),
            },
        ),
    )

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .select_related("user", "order")
            .annotate(
                _messages_count=Count(
                    "messages",
                    distinct=True,
                ),
                _agentlogs_count=Count(
                    "agentlogs",
                    distinct=True,
                ),
                _last_agent_event=Max(
                    "agentlogs__created_at",
                ),
            )
        )

    @admin.display(description="Order")
    def order_link(self, obj):
        if not obj.order_id:
            return "—"

        try:
            url = reverse(
                "admin:orders_order_change",
                args=[obj.order_id],
            )
        except NoReverseMatch:
            return str(obj.order)

        return format_html(
            '<a href="{}">{}</a>',
            url,
            getattr(
                obj.order,
                "tracking_number",
                None,
            ) or f"Order #{obj.order_id}",
        )

    @admin.display(
        description="Messages",
        ordering="_messages_count",
    )
    def messages_count(self, obj):
        value = getattr(
            obj,
            "_messages_count",
            None,
        )

        return (
            value
            if value is not None
            else obj.messages.count()
        )

    @admin.display(
        description="Agent Logs",
        ordering="_agentlogs_count",
    )
    def agentlogs_count(self, obj):
        value = getattr(
            obj,
            "_agentlogs_count",
            None,
        )

        return (
            value
            if value is not None
            else obj.agentlogs.count()
        )

    @admin.display(
        description="Last Agent Activity",
        ordering="_last_agent_event",
    )
    def last_agent_event(self, obj):
        return (
            getattr(obj, "_last_agent_event", None)
            or "—"
        )

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


# ============================================================
# MESSAGE ADMIN
# ============================================================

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
        "formatted_content",
        "created_at",
        "updated_at",
    )

    ordering = ("-created_at",)
    list_per_page = 50
    date_hierarchy = "created_at"

    fieldsets = (
        (
            "Message Information",
            {
                "fields": (
                    "conversation_link",
                    "role_badge",
                    "formatted_content",
                ),
            },
        ),
        (
            "Timestamps",
            {
                "classes": ("collapse",),
                "fields": (
                    "created_at",
                    "updated_at",
                ),
            },
        ),
    )

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .select_related(
                "conversation",
                "conversation__user",
                "conversation__order",
            )
        )

    @admin.display(description="Conversation")
    def conversation_link(self, obj):
        if not obj:
            return "—"

        return get_conversation_link(
            obj.conversation_id,
        )

    @admin.display(
        description="Role",
        ordering="role",
    )
    def role_badge(self, obj):
        if not obj:
            return "—"

        color, background = ROLE_STYLES.get(
            obj.role,
            DEFAULT_STYLE,
        )

        return make_badge(
            obj.get_role_display(),
            color,
            background,
        )

    @admin.display(description="Message Content")
    def formatted_content(self, obj):
        if not obj:
            return "—"

        return render_json_or_text(
            obj.content,
            max_height=650,
        )

    @admin.display(description="Content")
    def short_content(self, obj):
        is_json, _, formatted = parse_json_content(
            obj.content
        )

        prefix = "[JSON] " if is_json else ""

        return prefix + compact_text(formatted, 130)

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


# ============================================================
# AGENT LOG ADMIN
# ============================================================

@admin.register(AgentLog)
class AgentLogAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "conversation_link",
        "event_type_badge",
        "event_name",
        "short_message",
        "created_at",
    )

    list_display_links = (
        "id",
        "event_name",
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
        "conversation_link",
        "event_type_badge",
        "event_name",
        "formatted_message",
        "created_at",
        "updated_at",
    )

    ordering = ("-created_at",)
    list_per_page = 50
    date_hierarchy = "created_at"
    save_on_top = True

    fieldsets = (
        (
            "Event Information",
            {
                "fields": (
                    "conversation_link",
                    "event_type_badge",
                    "event_name",
                ),
            },
        ),
        (
            "Full Event Payload",
            {
                "fields": (
                    "formatted_message",
                ),
            },
        ),
        (
            "Timestamps",
            {
                "classes": ("collapse",),
                "fields": (
                    "created_at",
                    "updated_at",
                ),
            },
        ),
    )

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .select_related(
                "conversation",
                "conversation__user",
                "conversation__order",
            )
        )

    @admin.display(description="Conversation")
    def conversation_link(self, obj):
        if not obj or not obj.conversation_id:
            return "—"

        return get_conversation_link(
            obj.conversation_id,
            f"View Conversation #{obj.conversation_id}",
        )

    @admin.display(
        description="Event Type",
        ordering="event_type",
    )
    def event_type_badge(self, obj):
        color, background = EVENT_STYLES.get(
            obj.event_type,
            DEFAULT_STYLE,
        )

        return make_badge(
            obj.get_event_type_display(),
            color,
            background,
        )

    @admin.display(description="Event Name")
    def event_name(self, obj):
        if not obj:
            return "—"

        _, _, event_name, _ = parse_log_message(
            obj.message
        )

        return event_name

    @admin.display(description="Log Summary")
    def short_message(self, obj):
        if not obj:
            return "—"

        is_json, _, event_name, formatted = parse_log_message(
            obj.message
        )

        prefix = "[JSON] " if is_json else "[TEXT] "

        return (
            prefix
            + event_name
            + ": "
            + compact_text(formatted, 100)
        )

    @admin.display(description="Full Log Content")
    def formatted_message(self, obj):
        if not obj:
            return "—"

        return render_json_or_text(
            obj.message,
            max_height=750,
        )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        # Log records are read-only.
        return request.user.is_staff

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser
