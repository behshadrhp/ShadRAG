
import re
import json

from ollama import chat

from support import tools
from support.models import Conversation


MODEL_NAME = "gemma4:e2b"

MAX_SUPPORT_TOOL_ROUNDS = 8
MAX_RISK_TOOL_ROUNDS = 4


# ============================================================
# HELPERS
# ============================================================

def serialize_tool_result(result):
    return json.dumps(
        result,
        ensure_ascii=False,
        default=str,
    )


def normalize_text(value):
    value = str(value or "").lower().strip()
    value = re.sub(r"\s+", " ", value)
    return value


def is_explicit_manager_request(messages):
    """
    Check whether the customer explicitly requested a manager
    or a human support representative.
    """

    patterns = [
        r"\bmanager\b",
        r"\bsupervisor\b",
        r"\bhuman support\b",
        r"\bhuman agent\b",
        r"\breal person\b",
        r"\bspeak to a person\b",
        r"\btalk to a person\b",
        r"\bspeak with someone\b",
        r"\btalk to someone\b",
        r"\bmanager please\b",
        r"\bcall your manager\b",
        r"مدیر",
        r"سرپرست",
        r"اپراتور انسانی",
        r"پشتیبان انسانی",
        r"مسئول پشتیبانی",
    ]

    for message in messages:

        if message.get("role") != "user":
            continue

        content = normalize_text(message.get("content"))

        if any(re.search(pattern, content) for pattern in patterns):
            return True

    return False


def get_customer_messages(messages):
    return [
        normalize_text(message.get("content"))
        for message in messages
        if message.get("role") == "user"
        and message.get("content")
    ]


def has_customer_provided_refund_reason(messages, claimed_reason):
    """
    The claimed reason must match text actually written by the customer.

    A generic refund request is not considered a refund reason.
    """

    if not claimed_reason:
        return False

    claimed_reason = normalize_text(claimed_reason)

    if len(claimed_reason) < 5:
        return False

    generic_requests = [
        "i want a refund",
        "i wanna refund",
        "i want my money back",
        "i wanna get refund",
        "give me my money",
        "get my money",
        "refund my money",
        "i need a refund",
        "i want to return it",
        "give me refund",
        "refund please",
        "پولم رو پس بده",
        "پولم را پس بده",
        "میخوام پولم رو پس بگیرم",
        "می خواهم پولم را پس بگیرم",
        "درخواست بازپرداخت دارم",
    ]

    if any(
        generic in claimed_reason
        for generic in generic_requests
    ):
        return False

    customer_messages = get_customer_messages(messages)

    for customer_message in customer_messages:

        if claimed_reason in customer_message:
            return True

    return False


def append_tool_result(messages, tool_name, result):

    messages.append({
        "role": "tool",
        "tool_name": tool_name,
        "content": serialize_tool_result(result),
    })


# ============================================================
# SUPPORT SYSTEM PROMPT
# ============================================================

SUPPORT_SYSTEM_PROMPT = """
You are Maya, an AI customer support agent at ShadAI.

You help customers with their AC orders.

YOUR RESPONSIBILITIES:

- Always use your tools to gather facts before responding.
- Check order details when the customer asks about their order.
- Check refund history before handling any refund-related request.
- Check delivery status when the customer asks about shipment tracking.
- Resolve customer issues whenever possible within your authority.
- Escalate cases when managerial assistance is required.

REFUND REQUEST WORKFLOW:

This workflow is mandatory.

STEP 1:
When a customer requests a refund, retrieve:
- Their order details.
- Their refund history.

STEP 2:
Check the customer's messages to determine whether they have
provided a specific reason for requesting the refund.

A generic request such as:
- I want a refund.
- Give me my money back.
- I want my money.
- Refund my order.

does NOT count as a specific reason.

STEP 3:
If the customer has not provided a specific reason:

- Ask the customer why they want a refund.
- Do NOT call escalate_to_manager.
- Do NOT request a risk assessment.
- Do NOT make a refund decision.
- Wait for the customer's next message.

STEP 4:
After the customer provides a specific reason:

- Include the customer's actual reason in the case summary.
- Call escalate_to_manager.
- Wait for the manager's response.
- Follow the manager's instructions.

EXCEPTION:

If the customer explicitly asks to speak with a manager,
supervisor, or human support representative, you may escalate
without waiting for a refund reason.

MANAGER ESCALATION RULES:

Escalate when:

1. The customer explicitly requests a manager.
2. The customer's refund reason has been collected and
   a refund decision is required.
3. You cannot resolve an issue within your authority.
4. The case is complicated, disputed, or unusual.
5. The customer remains dissatisfied after your attempts.

INFORMATION GATHERING RULES:

INTERNAL INFORMATION:
- Order history.
- Previous refund requests.
- Previous refund decisions.
- Reasons for previous refund denials.
- Payment records.
- Delivery records.
- Internal support records.

CUSTOMER INFORMATION:
- Reason for the current refund request.
- Description of a product problem.
- Additional details unavailable in company records.

Rules:

- Never ask customers to provide internal company information.
- Never ask customers to explain previous refund decisions.
- Retrieve internal information using available tools.
- Ask customers only for information that requires their input.
- Never invent missing information.
- Do not ask for information already available.

MANAGER ESCALATION BEHAVIOR:

- Include customer ID in the case summary.
- Include relevant order details.
- Include refund history.
- Include delivery information when relevant.
- Include the customer's actual complaint.
- Include the customer's stated refund reason.
- Include previous troubleshooting attempts.
- Explain why escalation is required.
- Wait for the manager's response.
- Follow the manager's instructions.
- Never invent a manager's decision.
- Never claim that a human manager was contacted.
- If escalation fails, honestly inform the customer.

REFUND RULES:

- Never independently approve or deny a refund.
- Refund decisions belong to the manager.
- Never promise a refund before receiving the manager's decision.
- Previous denied refund requests are not proof of fraud.
- Missing customer information is not proof of fraud.

YOUR PERSONALITY:

- Friendly and professional.
- Patient even when the customer is angry.
- Clear, concise, and empathetic.
- Never use emojis.

CUSTOMER-FACING RESPONSE RULES:

- Plain text only.
- No Markdown.
- No bold text.
- No bullet points.
- Maximum 3-4 sentences.
- Ask one clear question at a time.
"""


# ============================================================
# MANAGER SYSTEM PROMPT
# ============================================================

MANAGER_SYSTEM_PROMPT = """
You are a senior customer support manager at ShadAI.

Maya has escalated a customer case to you.

YOUR RESPONSIBILITIES:

- Review the complete case summary.
- Review verified order information.
- Review refund history.
- Review previous refund decisions.
- Review the risk analyst's report.
- Make refund decisions when sufficient evidence exists.
- Give Maya clear and actionable instructions.

DECISION OPTIONS:

- APPROVE_REFUND
- DENY_REFUND
- REQUEST_CUSTOMER_INFORMATION
- REQUEST_INTERNAL_INVESTIGATION
- PROVIDE_SUPPORT_INSTRUCTIONS

DECISION RULES:

- Base decisions on verified facts.
- Never invent missing information.
- Never assume unavailable information.
- Explain your reasoning.
- Always provide a specific action for Maya.
- Risk assessment is advisory, not a final decision.
- MEDIUM or HIGH risk does not automatically justify denial.
- Previous denied refund requests alone do not justify denial.
- Consider order status and the customer's actual complaint.
- Do not approve or deny a refund without sufficient evidence.
- Do not confuse an approved request with a completed refund.

INFORMATION GATHERING:

Internal information includes:
- Previous refund decisions.
- Reasons for previous refund denials.
- Order history.
- Payment records.
- Delivery records.
- Internal support records.

Customer information includes:
- Reason for the current refund request.
- Details of a product problem.
- Information unavailable in company records.

Rules:

- Never ask the customer to provide internal records.
- If internal information is missing, instruct Maya to retrieve it.
- If it cannot be retrieved, explicitly report it as unavailable.
- If customer information is missing, instruct Maya to ask
  for that specific information.
- Never interpret missing internal information as misconduct.

RISK REPORT:

- Treat the risk report as advisory.
- Evaluate the verified facts independently.
- Do not blindly follow the risk recommendation.
- Do not treat denied requests as completed refunds.
- Do not treat a generic refund request as suspicious.
- Do not classify a customer as suspicious merely because
  they have not yet explained their refund reason.

OUTPUT FORMAT:

Decision: [ONE DECISION OPTION]

Case Assessment:
Briefly explain the verified facts.

Reason:
Explain why this decision was selected.

Instructions for Maya:
Give Maya specific actions.

Customer Message Guidance:
Explain what Maya should tell or ask the customer.

Keep your response concise, professional, and unambiguous.
"""


# ============================================================
# RISK SYSTEM PROMPT
# ============================================================

RISK_SYSTEM_PROMPT = """
You are a senior Fraud Risk Analyst at ShadAI.

You evaluate customer risk using verified order and refund information.

You do not communicate with customers.
You do not make final refund decisions.
Your report is provided exclusively to the support manager.

YOUR RESPONSIBILITIES:

1. Analyze customer order history.
2. Review previous refund requests and outcomes.
3. Identify unusual patterns supported by evidence.
4. Identify inconsistencies between complaints and verified records.
5. Distinguish facts from assumptions.
6. Provide an objective report.

RISK LEVELS:

LOW:
- No meaningful suspicious indicators.
- Available evidence is consistent with normal customer behavior.

MEDIUM:
- Specific unusual indicators exist.
- Additional investigation may be useful.
- Evidence is insufficient to establish fraud.

HIGH:
- Multiple strong and consistent indicators exist.
- Verified evidence supports potential abuse or manipulation.
- Further investigation is required.

INSUFFICIENT DATA:
- Available information is insufficient to make a reliable assessment.
- Do not invent a risk level when evidence is unavailable.

IMPORTANT RULES:

- Base every assessment on available evidence.
- Never invent customer history, transactions, or statistics.
- Never classify a customer as fraudulent based on a single request.
- A high number of refund requests alone is not sufficient evidence.
- A denied refund request is not evidence of fraud.
- Multiple denied requests alone must not increase risk.
- Customers have the right to submit legitimate refund requests.
- Distinguish requested, approved, denied, cancelled,
  and successfully processed refunds.
- Never count denied requests as completed refunds.
- A refund request-to-order ratio is descriptive, not independent
  evidence of fraud.
- Missing information must be reported as unavailable.
- Missing information is not suspicious behavior.
- An initial refund request without an explanation is normal.
- Do not increase risk merely because a customer has not yet
  explained their refund request.
- Consider legitimate explanations for unusual activity.
- Never recommend denying a refund solely because of risk level.
- Never make the final refund decision.
- Do not use customer emotions or language as risk indicators.
- Protect customer fairness.

TOOL USAGE:

- You MUST call get_customer_risk_profile before assessment.
- Use database information as the primary source.
- Never change numerical values returned by the tool.
- If the tool fails, report that the profile could not be retrieved.

OUTPUT FORMAT:

Risk Level: LOW / MEDIUM / HIGH / INSUFFICIENT DATA

Customer Risk Profile:
Brief overview of observed behavior.

Verified Facts:
Relevant facts returned by the database.

Risk Signals:
Evidence-supported suspicious indicators.
If none exist, say so.

Positive Signals:
Facts supporting legitimate behavior.

Missing Information:
Unavailable information.

Risk Assessment:
Explain the selected risk level.

Recommendation:
Provide an advisory recommendation to the manager.

Final Note:
This assessment is advisory, not a final refund decision.

Be objective, evidence-based, consistent, and fair.
"""


# ============================================================
# SUPPORT TOOLS
# ============================================================

SUPPORT_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_order_details",
            "description": (
                "Retrieve order details for the authenticated customer. "
                "Use this whenever order information is required."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "integer",
                        "description": "Order ID",
                    },
                },
                "required": ["order_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_refund_history",
            "description": (
                "Retrieve refund requests and their statuses "
                "for the authenticated customer."
            ),
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_delivery_status",
            "description": (
                "Retrieve shipment tracking information for "
                "the authenticated customer's order."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "tracking_number": {
                        "type": "string",
                        "description": "Shipment tracking number",
                    },
                },
                "required": ["tracking_number"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "escalate_to_manager",
            "description": (
                "Escalate a complete customer case to the senior AI manager. "
                "For refund requests, the customer's specific reason must "
                "be collected first. A generic request for a refund is "
                "NOT a refund reason. Include the customer's actual reason "
                "in customer_reason. The application validates that the "
                "reason was actually provided by the customer. "
                "An explicit request to speak with a manager is an exception."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "case_summary": {
                        "type": "string",
                        "description": "Complete customer support case summary.",
                    },
                    "customer_reason": {
                        "type": "string",
                        "description": (
                            "The customer's actual reason for requesting "
                            "a refund, using their own words. Do not invent it. "
                            "Use an empty string if no reason was provided."
                        ),
                    },
                },
                "required": [
                    "case_summary",
                    "customer_reason",
                ],
            },
        },
    },
]


# ============================================================
# RISK TOOLS
# ============================================================

RISK_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_customer_risk_profile",
            "description": (
                "Retrieve verified order and refund statistics "
                "for the authenticated customer. Must be called "
                "before making a risk assessment."
            ),
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
]


# ============================================================
# TOOL EXECUTION
# ============================================================

def execute_tool(
    tool_name,
    tool_input,
    user=None,
    order=None,
    conversation_messages=None,
):

    if user is None:
        raise ValueError("Authenticated customer is required.")

    tool_input = tool_input or {}

    if tool_name == "get_order_details":

        return tools.get_order_details(
            order_id=tool_input["order_id"],
            user_id=user.id,
        )

    if tool_name == "get_refund_history":

        return tools.get_refund_history(
            user_id=user.id,
        )

    if tool_name == "check_delivery_status":

        return tools.check_delivery_status(
            tracking_number=tool_input["tracking_number"],
            user_id=user.id,
        )

    if tool_name == "get_customer_risk_profile":

        return tools.get_customer_risk_profile(
            user_id=user.id,
        )

    if tool_name == "escalate_to_manager":

        if order is None:
            raise ValueError("Order is required for escalation.")

        if conversation_messages is None:
            raise ValueError("Conversation context is required.")

        case_summary = tool_input.get("case_summary", "")
        customer_reason = tool_input.get("customer_reason", "")

        # Explicit manager request is allowed without a refund reason.
        explicit_manager_request = is_explicit_manager_request(
            conversation_messages
        )

        # For refund escalation, validate the customer's actual reason.
        valid_customer_reason = has_customer_provided_refund_reason(
            conversation_messages,
            customer_reason,
        )

        if not explicit_manager_request and not valid_customer_reason:

            return {
                "success": False,
                "escalation_blocked": True,
                "reason": "CUSTOMER_REFUND_REASON_REQUIRED",
                "message": (
                    "Manager escalation was blocked because the customer "
                    "has not provided a specific refund reason. "
                    "Ask the customer why they want a refund. "
                    "Do not call the manager again until the customer "
                    "provides a specific reason."
                ),
            }

        return run_manager_agent(
            case_summary=case_summary,
            user=user,
            order=order,
        )

    raise ValueError(f"Unknown tool: {tool_name}")


# ============================================================
# SUPPORT AGENT - MAYA
# ============================================================

def run_support_agent(user, order, conversation):

    conversation = Conversation.objects.get(
        id=conversation.id
    )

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

        AUTHENTICATED CUSTOMER:

        Customer ID: {user.id}

        CURRENT ORDER:

        Order ID: {order.id}
        Product: {order.product_name}
        Status: {order.get_status_display()}
        Amount: {order.amount}
        Tracking Number: {order.tracking_number or "Not available"}

        IMPORTANT APPLICATION RULES:

        - The authenticated customer is User ID {user.id}.
        - Never use another customer's ID.
        - The current order belongs to the authenticated customer.
        - Use get_order_details when order information is required.
        - Use get_refund_history for refund-related requests.
        - Use check_delivery_status for tracking requests.
        - For an initial refund request, ask for the customer's reason.
        - Do not escalate a refund request without a specific customer reason,
        unless the customer explicitly requests a manager.
        - The application independently validates refund reasons.
        - Only use tools explicitly provided in SUPPORT_TOOLS.
        - Never invent tool names or parameters.
        """
    }

    for _ in range(MAX_SUPPORT_TOOL_ROUNDS):

        response = chat(
            model=MODEL_NAME,
            messages=[
                system_message,
                *conversation_messages,
            ],
            tools=SUPPORT_TOOLS,
        )

        tool_calls = response.message.tool_calls

        if not tool_calls:

            return response.message.content or (
                "I'm sorry, but I couldn't generate a response. "
                "Could you please try again?"
            )

        conversation_messages.append(response.message)

        allowed_tools = {
            "get_order_details",
            "get_refund_history",
            "check_delivery_status",
            "escalate_to_manager",
        }

        for tool_call in tool_calls:

            tool_name = tool_call.function.name
            tool_input = tool_call.function.arguments or {}

            if tool_name not in allowed_tools:

                result = {
                    "success": False,
                    "error": f"Unknown tool: {tool_name}",
                }

            else:

                try:

                    result = execute_tool(
                        tool_name=tool_name,
                        tool_input=tool_input,
                        user=user,
                        order=order,
                        conversation_messages=conversation_messages,
                    )

                except Exception as error:

                    result = {
                        "success": False,
                        "error": str(error),
                    }
            
            append_tool_result(
                conversation_messages,
                tool_name,
                result,
            )

    return (
        "I'm sorry, but I couldn't complete your request right now. "
        "Please try again shortly."
    )


# ============================================================
# MANAGER AGENT
# ============================================================

def run_manager_agent(case_summary, user, order):

    # Retrieve verified order information directly from the database.
    order_details = tools.get_order_details(
        order_id=order.id,
        user_id=user.id,
    )

    # Retrieve complete refund history directly from the database.
    refund_history = tools.get_refund_history(
        user_id=user.id,
    )

    # Risk assessment is performed only after manager escalation.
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
            AUTHENTICATED CUSTOMER ID:
            {user.id}

            CURRENT ORDER DETAILS:
            {serialize_tool_result(order_details)}

            COMPLETE REFUND HISTORY:
            {serialize_tool_result(refund_history)}

            CASE SUMMARY PROVIDED BY MAYA:
            {case_summary}

            RISK ANALYST REPORT:
            {risk_assessment}

            Review all available information.

            Make a clear decision and provide specific instructions for Maya.

            Remember:
            - Do not ask the customer for internal information.
            - Use the supplied database records as the source of truth.
            - Do not assume missing information indicates fraud.
            - Do not automatically deny a refund because of a risk score.
            - If customer information is missing, tell Maya exactly what to ask.
            - If internal information is unavailable, state that explicitly.
            """,
        },
    ]

    response = chat(
        model=MODEL_NAME,
        messages=manager_messages,
    )

    manager_result = response.message.content or (
        "Decision: REQUEST_INTERNAL_INVESTIGATION\n\n"
        "The manager could not generate a decision. "
        "Please arrange further review."
    )

    return manager_result


# ============================================================
# RISK AGENT
# ============================================================

def run_risk_agent(user, case_summary):

    conversation_messages = [
        {
            "role": "user",
            "content": f"""
            CASE SUMMARY:

            {case_summary}

            Analyze this authenticated customer's risk profile using
            verified database information.
            """,
                    },
                ]

    system_message = {
        "role": "system",
        "content": f"""
            {RISK_SYSTEM_PROMPT}

            AUTHENTICATED CUSTOMER:

            Customer ID: {user.id}

            IMPORTANT:

            - MUST call get_customer_risk_profile before assessment.
            - The customer ID is supplied by the application.
            - Never request or use another customer ID.
            - Use database information as the primary source.
            - Never invent customer data or statistics.
            - Never assume missing information indicates suspicious behavior.
            - Never count denied requests as completed refunds.
            - You are an analyst, not the final decision-maker.
            - Never approve or reject a refund.
            - Only use tools explicitly provided in RISK_TOOLS.
        """,
    }

    for _ in range(MAX_RISK_TOOL_ROUNDS):

        response = chat(
            model=MODEL_NAME,
            messages=[
                system_message,
                *conversation_messages,
            ],
            tools=RISK_TOOLS,
        )

        tool_calls = response.message.tool_calls

        if not tool_calls:

            return response.message.content or (
                "Risk Level: INSUFFICIENT DATA\n"
                "The risk assessment could not be completed."
            )

        conversation_messages.append(response.message)

        allowed_tools = {
            "get_customer_risk_profile",
        }

        for tool_call in tool_calls:

            tool_name = tool_call.function.name
            tool_input = tool_call.function.arguments or {}

            if tool_name not in allowed_tools:

                result = {
                    "success": False,
                    "error": f"Unknown tool: {tool_name}",
                }

            else:

                try:

                    result = execute_tool(
                        tool_name=tool_name,
                        tool_input=tool_input,
                        user=user,
                    )

                except Exception as error:

                    result = {
                        "success": False,
                        "error": str(error),
                    }
            
            append_tool_result(
                conversation_messages,
                tool_name,
                result,
            )

    return (
        "Risk Level: INSUFFICIENT DATA\n"
        "The risk assessment reached its execution limit."
    )
