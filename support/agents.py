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
        "type": "function",
        "function": {
            "name": "get_order_details",
            "description": (
                "Get complete order details. "
                "Use this whenever the customer asks about their order."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "integer",
                        "description": "Order ID"
                    }
                },
                "required": ["order_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_refund_history",
            "description": (
                "Retrieve refund history before handling "
                "any refund-related request."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "user_id": {
                        "type": "integer",
                        "description": "Customer ID"
                    }
                },
                "required": ["user_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "check_delivery_status",
            "description": (
                "Check shipment delivery status using tracking number."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "tracking_number": {
                        "type": "string",
                        "description": "Shipment tracking number"
                    }
                },
                "required": ["tracking_number"]
            }
        }
    }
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
        conversation_messages.append({
            "role": msg.role,
            "content": msg.content,
        })

    system_message = {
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

        IMPORTANT:
        - You MUST use get_order_details when the customer asks about their order.
        - You MUST use get_refund_history for refund-related requests.
        - You MUST use check_delivery_status for delivery tracking requests.
        - Only call tools that are explicitly provided.
        - Never invent tool names or parameters.
        """
    }

    while True:

        response = chat(
            model="gemma4:e2b",
            messages=[
                system_message,
                *conversation_messages,
            ],
            tools=SUPPORT_TOOLS,
        )

        tool_calls = response.message.tool_calls

        # No more tool calls: return final answer
        if not tool_calls:
            return response.message.content

        # Preserve assistant tool-call message
        conversation_messages.append(response.message)

        # Execute every requested tool
        for tool_call in tool_calls:

            tool_name = tool_call.function.name
            tool_input = tool_call.function.arguments

            # Validate tool name
            allowed_tools = {
                "get_order_details",
                "get_refund_history",
                "check_delivery_status",
            }

            if tool_name not in allowed_tools:
                result = {
                    "success": False,
                    "error": f"Unknown tool: {tool_name}",
                    "available_tools": list(allowed_tools),
                }
            else:
                try:
                    result = execute_tool(tool_name, tool_input)

                except Exception as e:
                    result = {
                        "success": False,
                        "error": str(e),
                    }
            
            # Send result back to model
            conversation_messages.append({
                "role": "tool",
                "tool_name": tool_name,
                "content": str(result),
            })
