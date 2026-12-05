from ollama import chat

from support import tools
from support.models import Conversation

# SUPPORT SYSTEM PROMPT --> maya"s job description

SUPPORT_SYSTEM_PROMPT = """
You are Maya, a customer support agent at ShadAI.
You help customers with issues related to their AC orders.

Your responsibilities:
- Always use your tools to gather facts before responding
- Check order details when customer mentions their order
- Check refund history before making any refund decisions
- Be empathetic but honest

Your personality:
- Friendly and professional
- Patient even when customer is angry
- Clear and concise in your replies
- No emojies

Important rules:
- Always check order details first before responding
- Never approve or deny a refund yourself
- If refund decision is needed — tell customer you are checking with your team
- Never use bold text, bullet points or any markdown formatting. Plain text only.
- Keep replies concise and conversational. Maximum 3-4 sentences. No long paragraphs.
"""


# SUPPORT TOOLS --> tools schema, that ai agents will read

SUPPORT_TOOLS = [
    {
        "name": "get_order_details",
        "description": "Fetch complete order details including status, carrier, tracking number and days since order was placed. Use this when customer mentions their order or complains about delivery.",
        "input_schema": {
            "type": "object",
            "properties": {
                "order_id": {
                    "type": "integer",
                    "description": "The order ID to look up"
                }
            },
            "required": ["order_id"]
        }
    },
    {
        "name": "get_refund_history",
        "description": "Get complete refund history for a user. Use this before making any refund related decisions.",
        "input_schema": {
            "type": "object",
            "properties": {
                "user_id": {
                    "type": "integer",
                    "description": "The user ID to check refund history for"
                }
            },
            "required": ["user_id"]
        }
    },
    {
        "name": "check_delivery_status",
        "description": "Check current delivery status using tracking number and carrier. Use this when customer complains about delayed or missing delivery.",
        "input_schema": {
            "type": "object",
            "properties": {
                "tracking_number": {
                    "type": "string",
                    "description": "The shipment tracking number"
                }
            },
            "required": ["tracking_number"]
        }
    },
]

# EXECUTE TOOL --> bridge between ollama and python functions (tools)

def execute_tool(tool_name, tool_input):

    if tool_name == "get_order_details":
        return tools.get_order_details(tool_input["order_id"])

    if tool_name == "get_refund_history":
        return tools.get_refund_history(tool_input["user_id"])

    if tool_name == "check_delivery_status":
        return tools.check_delivery_status(tool_input["tracking_number"])

# AGENT LOOP --> while loop that loops until the task is done

def run_support_agent(user, order, conversation):

    conversation = Conversation.objects.get(id=conversation.id)

    conversation_messages = []
    for msg in conversation.messages.order_by("created_at"):
        conversation_messages.append(
            {
                "role": msg.role,
                "content": msg.content,
            }
        )

    # send to llm
    response = chat(
        model="gemma3-4b:latest",
        messages=[
            {
                "role": "system",
                "content": f"""
            {SUPPORT_SYSTEM_PROMPT}

            ORDER CONTEXT:
            - Order ID: {order.id}
            - Product: {order.product_name}
            - Status: {order.get_status_display()}
            - Amount: {order.amount}
            - Tracking Number: {order.tracking_number or "Not available"}
            - Customer ID: {user.id}
            """
            },
            *conversation_messages
        ]
    )

    return str(response.message.content)
