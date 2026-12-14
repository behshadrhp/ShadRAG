import json

from django.http import JsonResponse
from django.shortcuts import render, get_object_or_404
from django.contrib.admin.views.decorators import staff_member_required

from orders.models import Order
from support.agents import run_support_agent
from support.models import Conversation, Message, MessageRoleType


def chat(request, order_id):

    if request.method == "POST":
        data = json.loads(request.body)
        user_message = data.get("message")

        if not user_message:
            return JsonResponse(
                {
                    "error": "empty message"
                },
                status=400,
            )

        user = request.user
        order = get_object_or_404(Order, id=order_id, user=user)

        conversation, created = Conversation.objects.get_or_create(user=user, order=order)

        Message.objects.create(conversation=conversation, role=MessageRoleType.USER, content=user_message)

        # send user message and conversation to LLM
        reply = run_support_agent(user, order, conversation)

        # store the LLM reply
        Message.objects.create(conversation=conversation, role=MessageRoleType.ASSISTANT, content=reply) 

        return JsonResponse({"reply": reply})


@staff_member_required
def dashboard(request):

    conversations = Conversation.objects.all().order_by("-created_at")
    
    context = {
        "conversations": conversations,
    }

    return render(request, "support/dashboard.html", context)


@staff_member_required
def conversation_detail(request, conversation_id):

    conversation = get_object_or_404(Conversation, id=conversation_id)
    messages = conversation.messages.order_by("created_at")
    agentlogs = conversation.agentlogs.order_by("created_at")

    context = {
        "conversation": conversation,
        "messages": messages,
        "agentlogs": agentlogs
    }

    return render(request, "support/conversation_detail.html", context)
