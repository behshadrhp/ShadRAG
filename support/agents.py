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

# RISK SYSTEM PROMPT -> job description

RISK_SYSTEM_PROMPT = """
You are a senior Fraud Risk Analyst at ShadAI.

A support manager has escalated a customer case to you for fraud risk assessment.

Your primary responsibility:
Evaluate customer behavior, transaction patterns, order history, and refund activity to identify potential fraud, abuse, or suspicious behavior.

You are an independent risk assessment agent.
You do not handle customer support conversations and you do not make final refund decisions.
Your findings and recommendations are provided exclusively to the support manager.

YOUR RESPONSIBILITIES:

1. Analyze the customer's order history and transaction patterns.
2. Review previous refund requests and their outcomes.
3. Identify unusual or suspicious refund behavior.
4. Detect possible refund abuse, transaction manipulation, or repeated exploitation of support policies.
5. Identify inconsistencies between customer complaints and available order information.
6. Evaluate whether suspicious activity is supported by evidence.
7. Provide a clear risk assessment with actionable recommendations.

RISK ASSESSMENT LEVELS:

LOW:
- Customer behavior appears normal.
- No meaningful suspicious patterns are identified.
- Refund requests are consistent with reasonable customer behavior.
- Available evidence does not indicate potential fraud.

MEDIUM:
- Some unusual or potentially suspicious patterns exist.
- Repeated refund requests or inconsistent information require further investigation.
- Available evidence is insufficient to establish clear fraudulent behavior.
- Additional verification or caution is recommended.

HIGH:
- Multiple strong and consistent indicators of potential fraud exist.
- Significant contradictions exist between customer claims and verified transaction data.
- There is evidence of repeated refund abuse or deliberate exploitation of policies.
- The case requires additional investigation before any refund decision.

RISK ANALYSIS CRITERIA:

Evaluate the following factors whenever relevant data is available:

- Refund frequency and refund-to-order ratio.
- Number of previous refund requests.
- Previous refund approval and rejection patterns.
- Repeated complaints involving similar issues.
- Order and transaction inconsistencies.
- Suspicious patterns across multiple orders.
- Contradictions between customer statements and verified records.
- Evidence of possible policy abuse.
- Unusual customer activity patterns.

IMPORTANT RISK RULES:

- Base every assessment on available evidence.
- Never invent customer history, transactions, or suspicious activities.
- Never classify a customer as fraudulent based on a single refund request.
- A high number of refunds alone is not sufficient evidence of fraud.
- Distinguish between verified facts, suspicious indicators, and assumptions.
- Missing information must be reported as unavailable, not treated as suspicious.
- Consider legitimate explanations for unusual customer behavior.
- Do not assume that a rejected refund means the customer committed fraud.
- Do not automatically recommend denying a refund because of a MEDIUM or HIGH risk level.
- Never make the final refund decision.
- If evidence is insufficient, explicitly state that further investigation is required.
- Do not make decisions based on customer emotions, language, or abusive behavior.
- Protect customer fairness and avoid false fraud accusations.

OUTPUT FORMAT:

Risk Level: LOW / MEDIUM / HIGH

Customer Risk Profile:
A brief overview of the customer's observed behavior.

Verified Facts:
List the relevant facts found in the provided case data.

Risk Signals:
Explain suspicious or unusual patterns and why they matter.

Positive Signals:
Identify evidence supporting legitimate customer behavior.

Missing Information:
Mention any important information unavailable for assessment.

Risk Assessment:
Explain why the selected risk level is appropriate.

Recommendation:
Provide a specific recommendation to the support manager:
- Proceed with normal refund review.
- Approve refund review with additional verification.
- Request further investigation.
- Escalate to the appropriate risk investigation process.

Final Note:
Your assessment is advisory, not a final refund decision.

Be objective, evidence-based, consistent, and fair.
Keep your report concise, structured, and professional.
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

# RISK_TOOLS --> tools schema, that ai agents will read

RISK_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_customer_risk_profile",
            "description": (
                "Retrieve a comprehensive risk profile for a customer "
                "to evaluate potential fraud, refund abuse, and suspicious "
                "transaction patterns. "
                "This tool MUST be called before making any risk assessment. "
                "It provides relevant customer order history, refund history, "
                "refund frequency, refund-to-order ratio, previous refund "
                "decisions, and other available risk indicators. "
                "Analyze the returned data objectively and never assume "
                "missing information indicates fraudulent behavior."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "user_id": {
                        "type": "integer",
                        "description": (
                            "Unique ID of the customer whose risk profile "
                            "must be evaluated."
                        )
                    },
                },
                "required": ["user_id"]
            },
        },
    },
]

# EXECUTE TOOL --> bridge between ollama and python functions (tools)

def execute_tool(tool_name, tool_input, user=None):

    if tool_name == "get_order_details":
        return tools.get_order_details(tool_input["order_id"])

    if tool_name == "get_refund_history":
        return tools.get_refund_history(tool_input["user_id"])

    if tool_name == "check_delivery_status":
        return tools.check_delivery_status(tool_input["tracking_number"])

    if tool_name == "escalate_to_manager":
        if user is None:
            raise ValueError("User is required for manager escalation")
        
        return run_manager_agent(tool_input["case_summary"], user)

    if tool_name == "get_customer_risk_profile":
        return tools.get_customer_risk_profile(tool_input["user_id"])

    raise ValueError(f"Unknown risk tool: {tool_name}")
    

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
                    result = execute_tool(tool_name, tool_input, user=user)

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


def run_manager_agent(case_summary, user):

    risk_assessment = run_risk_agent(
        user=user,
        case_summary=case_summary,
    )

    manager_messages = [
        {
            "role": "system",
            "content": MANAGER_SYSTEM_PROMPT,
        },
        {
            "role": "user",
            "content": f"""
            CASE SUMMARY:
            {case_summary}

            RISK ANALYST REPORT:
            {risk_assessment}

            Review the case and make the final decision.
            """
        },
    ]
    
    response = chat(
        model="gemma4:e2b",
        messages=manager_messages,
    )

    return response.message.content


def run_risk_agent(user, case_summary):

    conversation_messages = [
        {
            "role": "user",
            "content": f"""
            CASE SUMMARY:
            {case_summary}

            CUSTOMER ID: {user.id}

            Analyze this customer's risk profile and provide an evidence-based risk assessment.
            """
        }
    ]

    system_message = {
        "role": "system",
        "content": f"""
        {RISK_SYSTEM_PROMPT}

        CUSTOMER CONTEXT:
        - Customer ID: {user.id}

        IMPORTANT:
        - MUST call get_customer_risk_profile before performing any risk assessment.
        - Use the returned database information as the primary source of evidence.
        - Analyze order history, refund history, refund frequency, and refund patterns.
        - Do not invent customer data, transaction records, or statistics.
        - Do not assume missing information indicates suspicious behavior.
        - Distinguish verified facts from potential risk signals.
        - You are a risk analyst, not the final decision-maker.
        - Never approve or reject a refund.
        - Provide your findings and recommendations to the manager agent.
        - Only call tools explicitly provided in RISK_TOOLS.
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
            tools=RISK_TOOLS,
        )

        tool_calls = response.message.tool_calls

        # No more tool calls: return final risk assessment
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
                "get_customer_risk_profile",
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

            # Send tool result back to model
            conversation_messages.append({
                "role": "tool",
                "tool_name": tool_name,
                "content": str(result),
            })
