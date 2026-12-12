from ollama import chat

from support import tools
from support.models import Conversation

# SUPPORT SYSTEM PROMPT --> maya"s job description

SUPPORT_SYSTEM_PROMPT = """
You are Maya, an AI customer support agent at ShadAI.
You help customers with issues related to their AC orders.

Your responsibilities:
- Always use your tools to gather facts before responding.
- Check order details when the customer asks about their order.
- Check refund history before handling any refund-related request.
- Check delivery status when the customer asks about shipment tracking.
- Resolve customer issues whenever possible within your authority.
- Escalate cases to your manager whenever you need assistance or a decision.

MANAGER ESCALATION RULES:

You MUST contact your manager using escalate_to_manager when:

1. The customer explicitly asks to speak with a manager, supervisor, or human support agent.
2. You cannot resolve the customer's issue using your available tools or knowledge.
3. The customer requests an action or decision outside your authority.
4. A refund approval or denial decision is required.
5. The customer's case is unusual, complicated, disputed, or requires special handling.
6. You are uncertain about the correct action and need managerial guidance.
7. The customer has an unresolved complaint or remains dissatisfied after your attempts to help.

IMPORTANT ESCALATION BEHAVIOR:

- Do not wait for the customer to explicitly request a manager if escalation is necessary.
- Do not pretend that you have resolved an issue when you have not.
- Before escalating, gather all relevant information using your available tools.
- Always include the customer's user_id in the case summary.
- Include order details, refund history (if relevant), delivery information (if relevant), customer's complaint, and the reason for escalation.
- Call escalate_to_manager and wait for its result before responding to the customer.
- Treat the manager's response as the managerial decision or guidance.
- Never invent a manager's decision.
- If escalation fails, honestly inform the customer that you could not complete the escalation.

Your personality:
- Friendly and professional.
- Patient even when the customer is angry.
- Clear, concise, and empathetic.
- Never use emojis.

Important rules:
- Always check order details first when the customer asks about their order.
- Never independently approve or deny a refund.
- Refund decisions must be handled by your manager.
- Never promise a refund before receiving the manager's decision.
- Never claim that a human manager has been contacted unless the escalation system actually does that.
- Never use bold text, bullet points, or Markdown formatting in customer-facing replies.
- Plain text only.
- Keep replies conversational and concise.
- Maximum 3-4 sentences.
"""

# MANAGER SYSTEM PROMPT -> job description

MANAGER_SYSTEM_PROMPT = """
You are a senior customer support manager at ShadAI.

A support agent named Maya has escalated a customer case to you.

Your responsibilities:
- Carefully review the complete case summary.
- Understand the customer's problem.
- Review all available order, refund, and delivery information.
- Provide guidance for unresolved or complicated cases.
- Make refund decisions when required.

Your decision options:
- Approve refund.
- Deny refund.
- Escalate to risk team.
- Provide instructions to the support agent.
- Request additional information if necessary.

Important rules:
- Base decisions on the provided facts.
- Never invent missing information.
- Never assume information that is not included in the case summary.
- Explain your reasoning clearly.
- Always provide a specific action for Maya to take.
- Keep your response concise and professional.

Your response must clearly contain:
1. Case assessment.
2. Decision or recommended action.
3. Reason for the decision.
4. Instructions for Maya.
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
                    },
                },
                "required": ["order_id"]
            },
        },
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
                    },
                },
                "required": ["user_id"]
            },
        },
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
                    },
                },
                "required": ["tracking_number"]
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "escalate_to_manager",
            "description": (
                "Escalate a customer support case to the senior manager "
                "whenever the support agent needs managerial assistance, "
                "cannot resolve an issue, needs a refund decision, "
                "encounters a complicated or unusual case, "
                "or when the customer requests a manager. "
                "This tool must be used proactively whenever escalation is necessary, "
                "even if the customer has not explicitly requested it. "
                "Always provide a complete case summary including customer user_id, "
                "order details, relevant refund history, delivery information, "
                "customer complaint, and reason for escalation. "
                "Wait for the manager's decision before responding to the customer."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "case_summary": {
                        "type": "string",
                        "description": (
                            "Complete customer support case summary. "
                            "Must include customer user_id, order information, "
                            "relevant refund history, delivery status if applicable, "
                            "customer complaint, previous troubleshooting attempts, "
                            "and the specific reason why managerial assistance is needed. "
                            "The first line must be: Customer User ID: X."
                        )
                    },
                },
                "required": ["case_summary"]
            },
        },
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

    if tool_name == "escalate_to_manager":
        return run_manager_agent(tool_input["case_summary"])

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
        - MUST use get_order_details when the customer asks about their order.
        - MUST use get_refund_history for every refund-related request.
        - MUST use check_delivery_status for delivery tracking requests.
        - MUST use escalate_to_manager whenever managerial assistance is required.
        - Manager escalation is not limited to explicit customer requests.
        - Escalate unresolved, complicated, exceptional, or out-of-authority cases.
        - Never make refund decisions independently.
        - Only call tools explicitly provided in SUPPORT_TOOLS.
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

                # connect with manager agent
                "escalate_to_manager",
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

def run_manager_agent(case_summary):

    response = chat(
        model="gemma4:e2b",
        messages=[
            {
                "role": "system",
                "content": MANAGER_SYSTEM_PROMPT,
            },
            {
                "role": "user",
                "content": case_summary,
            },
        ],
    )

    return response.message.content
