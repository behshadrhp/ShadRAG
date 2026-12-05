import json
import time

from django.http import JsonResponse
from django.shortcuts import render, get_object_or_404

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
        reply = run_support_agent(user_message, conversation.id)

        # store the LLM reply
        Message.objects.create(conversation=conversation, role=MessageRoleType.AGENT, content=reply) 
        
        return JsonResponse({"reply": reply})
