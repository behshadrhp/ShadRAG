from django.db import models
from django.contrib.auth import get_user_model

from orders.models import Order

User = get_user_model()


class Conversation(models.Model):

    # Relation
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="conversations")
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="conversations")

    # Timestamp
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def manager_involved(self):
        return self.agentlogs.filter(event_type=AgentLogEventType.MANAGER).exists()

    @property
    def risk_assessed(self):
        return self.agentlogs.filter(event_type=AgentLogEventType.RISK).exists()
    
    def __str__(self):
        return f"Conversation #{self.id} - {self.user.username} / Order #{self.order.tracking_number}"


class MessageRoleType(models.TextChoices):
    USER = "user", "User"
    ASSISTANT = "assistant", "Assistant"


class Message(models.Model):

    # Relation
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")

    # Initial
    role = models.CharField(max_length=10, choices=MessageRoleType.choices)
    content = models.TextField()

    # Timestamp
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.role}: {self.content[:50]}"


class AgentLogEventType(models.TextChoices):
    SUPPORT = "support", "Support Agent"
    TOOL_CALL = "tool_call", "Tool Call"
    TOOL_RESULT = "tool_result", "Tool Result"
    MANAGER = "manager", "Manager Agent"
    RISK = "risk", "Risk Agent"
    FINAL = "final", "Final Reply"


class AgentLog(models.Model):

    # Relation
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="agentlogs")

    # Initial
    event_type = models.CharField(max_length=25, choices=AgentLogEventType.choices)
    message = models.TextField()

    # Timestamp
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"({self.event_type}) {self.message[:50]}"
