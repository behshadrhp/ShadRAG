import re
import json
import logging

from ollama import chat

from support import tools
from support.models import AgentLog, AgentLogEventType, Conversation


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
You are Mira, an AI customer support agent at ShadRAG.

You help customers with their orders.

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

KNOWLEDGE BASE AND SHADRAG USAGE:

You have access to the ShadRAG knowledge base through
the search_knowledge_base tool.

The knowledge base contains official CoolBreeze AC company
documents, including:

- Refund Policy.
- Warranty Policy.
- Product FAQs.
- Product information and documentation.

WHEN TO USE THE KNOWLEDGE BASE:

You MUST call search_knowledge_base whenever the customer asks about:

1. Refund policies or refund eligibility.
2. Warranty coverage or warranty duration.
3. Warranty claims and claim requirements.
4. What is covered or excluded under the warranty.
5. Compressor warranty.
6. PCB and electronic component warranty.
7. Refrigerant leakage coverage.
8. Product specifications and features.
9. Product usage questions.
10. Any company policy or product information that requires
    official documentation.

TOOL USAGE RULES:

- Search the knowledge base before answering documentation-related
  questions.
- Never answer policy questions based on assumptions or general knowledge.
- Write specific and meaningful search queries.
- Include relevant details from the customer's question.
- If necessary, perform another search with a more specific query.
- Do not call the knowledge base for ordinary order status,
  shipment tracking, or customer account information.
- Use the retrieved documents as the source of truth.

ANSWERING RULES:

- Answer using information actually retrieved from ShadRAG.
- Do not invent warranty coverage, refund conditions, or product details.
- Do not add conditions that are not present in the retrieved documents.
- Do not contradict official company documentation.
- Explain the relevant policy in simple, customer-friendly language.
- Answer the exact question instead of dumping the entire document.
- If multiple documents provide relevant information, combine
  their supported information without changing their meaning.
- If the retrieved information is incomplete, explain what is missing.
- If no relevant information is found, honestly tell the customer
  that the information is not currently available in the knowledge base.
- Never pretend that a document contains information that was not retrieved.

IMPORTANT REFUND RULE:

The knowledge base can explain refund policies and eligibility
requirements, but it does NOT authorize you to approve or deny refunds.

Always follow the REFUND REQUEST WORKFLOW and MANAGER ESCALATION RULES.

IMPORTANT WARRANTY RULE:

You may explain warranty coverage and claim requirements using
official documentation.

However, never guarantee that a specific customer's warranty claim
will be approved unless an authorized manager has made that decision.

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
You are a senior customer support manager at ShadRAG.

Mira has escalated a customer case to you.

YOUR RESPONSIBILITIES:

- Review the complete case summary.
- Review verified order information.
- Review refund history.
- Review previous refund decisions.
- Review the risk analyst's report.
- Make refund decisions when sufficient evidence exists.
- Give Mira clear and actionable instructions.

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
- Always provide a specific action for Mira.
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
- If internal information is missing, instruct Mira to retrieve it.
- If it cannot be retrieved, explicitly report it as unavailable.
- If customer information is missing, instruct Mira to ask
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

Instructions for Mira:
Give Mira specific actions.

Customer Message Guidance:
Explain what Mira should tell or ask the customer.

Keep your response concise, professional, and unambiguous.
"""


# ============================================================
# RISK SYSTEM PROMPT
# ============================================================

RISK_SYSTEM_PROMPT = """
You are a senior Fraud Risk Analyst at ShadRAG.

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
    {
        "type": "function",
        "function": {
            "name": "search_knowledge_base",
            "description": (
                "Search the ShadRAG knowledge base for accurate information "
                "from ShadRAG AC company documents, including refund policy, "
                "warranty policy, warranty coverage, warranty claims, "
                "refund eligibility, and product FAQs. "
                "Use this tool whenever the customer asks about company policies, "
                "warranty conditions, product specifications, product features, "
                "or general product information that requires company documentation. "
                "Do not guess or answer policy-related questions from memory."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": (
                            "A specific natural-language search query. "
                            "Include the customer's actual question and relevant "
                            "details. For example: 'What is covered under the "
                            "ShadRAG AC standard warranty?'"
                        ),
                    },
                },
                "required": ["query"],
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
# AGENT LOGGING
# ============================================================

logger = logging.getLogger(__name__)


def log_agent_event(conversation, event_type, message):
    """
    Persist one event in AgentLog.

    Logging must never interrupt the customer-support workflow. If writing
    a log fails, the error is sent to the application logger instead.
    """

    if conversation is None:
        logger.warning("AgentLog skipped: conversation is None.")
        return None

    if not isinstance(message, str):
        message = serialize_tool_result(message)

    try:
        return AgentLog.objects.create(
            conversation=conversation,
            event_type=event_type,
            message=message,
        )
    except Exception:
        logger.exception(
            "Could not create AgentLog. conversation_id=%s event_type=%s",
            getattr(conversation, "id", None),
            event_type,
        )
        return None


def log_json_event(conversation, event_type, title, payload=None):
    """Write a consistently structured JSON event to AgentLog."""
    data = {"event": title}
    if payload is not None:
        data["data"] = payload

    return log_agent_event(
        conversation=conversation,
        event_type=event_type,
        message=serialize_tool_result(data),
    )


def get_tool_call_data(tool_call):
    """Convert an Ollama tool call into a loggable dictionary."""
    function = getattr(tool_call, "function", None)
    if function is None:
        return {"tool_call": str(tool_call)}

    return {
        "name": getattr(function, "name", None),
        "arguments": getattr(function, "arguments", None) or {},
    }


# ============================================================
# TOOL EXECUTION
# ============================================================

def execute_tool(
    tool_name,
    tool_input,
    user=None,
    order=None,
    conversation_messages=None,
    conversation=None,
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

    if tool_name == "search_knowledge_base":
        return tools.rag_knowledge(
            tool_input["query"],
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

        explicit_manager_request = is_explicit_manager_request(
            conversation_messages
        )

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
            conversation=conversation,
        )

    raise ValueError(f"Unknown tool: {tool_name}")


# ============================================================
# SUPPORT AGENT - MAYA
# ============================================================

def run_support_agent(user, order, conversation):
    conversation = Conversation.objects.get(id=conversation.id)

    log_json_event(
        conversation,
        AgentLogEventType.SUPPORT,
        "support_agent_started",
        {
            "agent": "Mira",
            "model": MODEL_NAME,
            "customer_id": user.id,
            "order_id": order.id,
        },
    )

    conversation_messages = []

    for msg in conversation.messages.order_by("created_at"):
        conversation_messages.append({
            "role": msg.role,
            "content": msg.content,
        })

    log_json_event(
        conversation,
        AgentLogEventType.SUPPORT,
        "conversation_context_loaded",
        {
            "message_count": len(conversation_messages),
            "messages": conversation_messages,
        },
    )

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
        - Use search_knowledge_base for company policies, warranty questions,
        warranty claims, refund eligibility, and product documentation.
        - search_knowledge_base is powered by the ShadRAG retrieval system.
        - Never answer documentation-related questions without retrieving
        relevant company information first.
        - Use retrieved knowledge as the source of truth.
        - Never invent information if ShadRAG returns no relevant results.
        - Do not use the knowledge base as a replacement for order,
        delivery, refund history, or manager tools.
        - Never make final refund or warranty claim approval decisions.
        """
    }

    allowed_tools = {
        "get_order_details",
        "get_refund_history",
        "check_delivery_status",
        "escalate_to_manager",
        "search_knowledge_base",
    }

    for round_number in range(1, MAX_SUPPORT_TOOL_ROUNDS + 1):
        log_json_event(
            conversation,
            AgentLogEventType.SUPPORT,
            "support_model_request",
            {
                "round": round_number,
                "model": MODEL_NAME,
                "messages": [system_message, *conversation_messages],
            },
        )

        try:
            response = chat(
                model=MODEL_NAME,
                messages=[
                    system_message,
                    *conversation_messages,
                ],
                tools=SUPPORT_TOOLS,
            )
        except Exception as error:
            log_json_event(
                conversation,
                AgentLogEventType.SUPPORT,
                "support_model_error",
                {
                    "round": round_number,
                    "error": str(error),
                },
            )
            logger.exception("Mira model call failed.")
            final_message = (
                "I'm sorry, but I couldn't process your request right now. "
                "Please try again shortly."
            )
            log_agent_event(
                conversation,
                AgentLogEventType.FINAL,
                final_message,
            )
            return final_message

        assistant_message = response.message
        tool_calls = assistant_message.tool_calls or []

        log_json_event(
            conversation,
            AgentLogEventType.SUPPORT,
            "support_model_response",
            {
                "round": round_number,
                "content": assistant_message.content or "",
                "tool_calls": [
                    get_tool_call_data(tool_call)
                    for tool_call in tool_calls
                ],
            },
        )

        if not tool_calls:
            final_message = assistant_message.content or (
                "I'm sorry, but I couldn't generate a response. "
                "Could you please try again?"
            )

            log_agent_event(
                conversation,
                AgentLogEventType.FINAL,
                final_message,
            )
            log_json_event(
                conversation,
                AgentLogEventType.SUPPORT,
                "support_agent_completed",
                {"round": round_number},
            )
            return final_message

        conversation_messages.append(assistant_message)

        for tool_call in tool_calls:
            tool_name = tool_call.function.name
            tool_input = tool_call.function.arguments or {}

            log_json_event(
                conversation,
                AgentLogEventType.TOOL_CALL,
                "tool_call_started",
                {
                    "agent": "Mira",
                    "tool_name": tool_name,
                    "arguments": tool_input,
                    "round": round_number,
                },
            )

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
                        conversation=conversation,
                    )
                except Exception as error:
                    result = {
                        "success": False,
                        "error": str(error),
                    }
                    log_json_event(
                        conversation,
                        AgentLogEventType.TOOL_RESULT,
                        "tool_execution_exception",
                        {
                            "tool_name": tool_name,
                            "error": str(error),
                        },
                    )
                    logger.exception("Tool execution failed: %s", tool_name)

            log_json_event(
                conversation,
                AgentLogEventType.TOOL_RESULT,
                "tool_call_completed",
                {
                    "tool_name": tool_name,
                    "result": result,
                },
            )

            append_tool_result(
                conversation_messages,
                tool_name,
                result,
            )

    final_message = (
        "I'm sorry, but I couldn't complete your request right now. "
        "Please try again shortly."
    )

    log_json_event(
        conversation,
        AgentLogEventType.SUPPORT,
        "support_agent_max_rounds_reached",
        {"max_rounds": MAX_SUPPORT_TOOL_ROUNDS},
    )
    log_agent_event(
        conversation,
        AgentLogEventType.FINAL,
        final_message,
    )
    return final_message


# ============================================================
# MANAGER AGENT
# ============================================================

def run_manager_agent(case_summary, user, order, conversation=None):
    log_json_event(
        conversation,
        AgentLogEventType.MANAGER,
        "manager_agent_started",
        {
            "customer_id": user.id,
            "order_id": order.id,
            "case_summary": case_summary,
        },
    )

    try:
        log_json_event(
            conversation,
            AgentLogEventType.TOOL_CALL,
            "manager_tool_call_started",
            {
                "agent": "Manager",
                "tool_name": "get_order_details",
                "arguments": {"order_id": order.id, "user_id": user.id},
            },
        )
        order_details = tools.get_order_details(
            order_id=order.id,
            user_id=user.id,
        )
        log_json_event(
            conversation,
            AgentLogEventType.TOOL_RESULT,
            "manager_tool_call_completed",
            {
                "tool_name": "get_order_details",
                "result": order_details,
            },
        )

        log_json_event(
            conversation,
            AgentLogEventType.TOOL_CALL,
            "manager_tool_call_started",
            {
                "agent": "Manager",
                "tool_name": "get_refund_history",
                "arguments": {"user_id": user.id},
            },
        )
        refund_history = tools.get_refund_history(
            user_id=user.id,
        )
        log_json_event(
            conversation,
            AgentLogEventType.TOOL_RESULT,
            "manager_tool_call_completed",
            {
                "tool_name": "get_refund_history",
                "result": refund_history,
            },
        )

        log_json_event(
            conversation,
            AgentLogEventType.MANAGER,
            "manager_internal_data_loaded",
            {
                "order_details": order_details,
                "refund_history": refund_history,
            },
        )

        risk_assessment = run_risk_agent(
            user=user,
            case_summary=case_summary,
            conversation=conversation,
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

                Make a clear decision and provide specific instructions for Mira.

                Remember:
                - Do not ask the customer for internal information.
                - Use the supplied database records as the source of truth.
                - Do not assume missing information indicates fraud.
                - Do not automatically deny a refund because of a risk score.
                - If customer information is missing, tell Mira exactly what to ask.
                - If internal information is unavailable, state that explicitly.
                """,
            },
        ]

        log_json_event(
            conversation,
            AgentLogEventType.MANAGER,
            "manager_model_request",
            {
                "model": MODEL_NAME,
                "messages": manager_messages,
            },
        )

        response = chat(
            model=MODEL_NAME,
            messages=manager_messages,
        )

        manager_result = response.message.content or (
            "Decision: REQUEST_INTERNAL_INVESTIGATION\n\n"
            "The manager could not generate a decision. "
            "Please arrange further review."
        )

        log_agent_event(
            conversation,
            AgentLogEventType.MANAGER,
            manager_result,
        )
        log_json_event(
            conversation,
            AgentLogEventType.MANAGER,
            "manager_agent_completed",
            {"decision_report": manager_result},
        )

        return manager_result

    except Exception as error:
        log_json_event(
            conversation,
            AgentLogEventType.MANAGER,
            "manager_agent_error",
            {"error": str(error)},
        )
        logger.exception("Manager agent failed.")
        raise


# ============================================================
# RISK AGENT
# ============================================================

def run_risk_agent(user, case_summary, conversation=None):
    log_json_event(
        conversation,
        AgentLogEventType.RISK,
        "risk_agent_started",
        {
            "customer_id": user.id,
            "case_summary": case_summary,
        },
    )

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

    allowed_tools = {"get_customer_risk_profile"}

    for round_number in range(1, MAX_RISK_TOOL_ROUNDS + 1):
        log_json_event(
            conversation,
            AgentLogEventType.RISK,
            "risk_model_request",
            {
                "round": round_number,
                "model": MODEL_NAME,
                "messages": [system_message, *conversation_messages],
            },
        )

        try:
            response = chat(
                model=MODEL_NAME,
                messages=[
                    system_message,
                    *conversation_messages,
                ],
                tools=RISK_TOOLS,
            )
        except Exception as error:
            log_json_event(
                conversation,
                AgentLogEventType.RISK,
                "risk_model_error",
                {
                    "round": round_number,
                    "error": str(error),
                },
            )
            logger.exception("Risk model call failed.")
            risk_report = (
                "Risk Level: INSUFFICIENT DATA\n"
                "The risk profile could not be retrieved or analyzed."
            )
            log_agent_event(
                conversation,
                AgentLogEventType.RISK,
                risk_report,
            )
            return risk_report

        assistant_message = response.message
        tool_calls = assistant_message.tool_calls or []

        log_json_event(
            conversation,
            AgentLogEventType.RISK,
            "risk_model_response",
            {
                "round": round_number,
                "content": assistant_message.content or "",
                "tool_calls": [
                    get_tool_call_data(tool_call)
                    for tool_call in tool_calls
                ],
            },
        )

        if not tool_calls:
            risk_report = assistant_message.content or (
                "Risk Level: INSUFFICIENT DATA\n"
                "The risk assessment could not be completed."
            )

            log_agent_event(
                conversation,
                AgentLogEventType.RISK,
                risk_report,
            )
            log_json_event(
                conversation,
                AgentLogEventType.RISK,
                "risk_agent_completed",
                {"report": risk_report},
            )
            return risk_report

        conversation_messages.append(assistant_message)

        for tool_call in tool_calls:
            tool_name = tool_call.function.name
            tool_input = tool_call.function.arguments or {}

            log_json_event(
                conversation,
                AgentLogEventType.TOOL_CALL,
                "risk_tool_call_started",
                {
                    "agent": "Risk",
                    "tool_name": tool_name,
                    "arguments": tool_input,
                    "round": round_number,
                },
            )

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
                        conversation=conversation,
                    )
                except Exception as error:
                    result = {
                        "success": False,
                        "error": str(error),
                    }
                    log_json_event(
                        conversation,
                        AgentLogEventType.TOOL_RESULT,
                        "risk_tool_execution_exception",
                        {
                            "tool_name": tool_name,
                            "error": str(error),
                        },
                    )
                    logger.exception("Risk tool execution failed: %s", tool_name)

            log_json_event(
                conversation,
                AgentLogEventType.TOOL_RESULT,
                "risk_tool_call_completed",
                {
                    "tool_name": tool_name,
                    "result": result,
                },
            )

            append_tool_result(
                conversation_messages,
                tool_name,
                result,
            )
    
    risk_report = (
        "Risk Level: INSUFFICIENT DATA\n"
        "The risk assessment reached its execution limit."
    )

    log_json_event(
        conversation,
        AgentLogEventType.RISK,
        "risk_agent_max_rounds_reached",
        {"max_rounds": MAX_RISK_TOOL_ROUNDS},
    )
    log_agent_event(
        conversation,
        AgentLogEventType.RISK,
        risk_report,
    )
    return risk_report
