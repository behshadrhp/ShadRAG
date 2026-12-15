from datetime import timedelta

from django.utils import timezone

from orders.models import (
    Order,
    RefoundRequest,
    Tracking,
    RefoundRequestStatusType,
)

from support.rag import search_knowledge_base


def get_order_details(order_id, user_id):
    """
    Retrieve an order only if it belongs to the requesting customer.
    """

    try:
        order = Order.objects.get(
            id=order_id,
            user_id=user_id,
        )

        return {
            "success": True,
            "order_id": order.id,
            "product_name": order.product_name,
            "amount": str(order.amount),
            "status": order.status,
            "carrier": order.carrier,
            "tracking_number": order.tracking_number,
            "delivery_address": order.delivery,
            "ordered_on": order.created_at.strftime("%d %b %Y"),
            "days_since_order": (
                timezone.now() - order.created_at
            ).days,
        }

    except Order.DoesNotExist:
        return {
            "success": False,
            "error": "Order not found or does not belong to this customer.",
        }


def get_refund_history(user_id):
    """
    Retrieve refund requests belonging to a customer.
    """

    refunds = (
        RefoundRequest.objects
        .filter(user_id=user_id)
        .select_related("order")
        .order_by("-created_at")
    )

    history = []

    for refund in refunds:
        history.append({
            "order_id": refund.order.id,
            "product": refund.order.product_name,
            "description": refund.description,
            "status": refund.status,
            "requested_on": refund.created_at.strftime("%d %b %Y"),

            # The current model information does not establish
            # a separate rejection-reason field.
            "rejection_reason_available": False,
        })

    return {
        "user_id": user_id,
        "total_refund_requests": len(history),
        "history": history,
    }


def check_delivery_status(tracking_number, user_id):
    """
    Retrieve tracking information only for the customer's own orders.
    """

    tracking = (
        Tracking.objects
        .filter(
            order__tracking_number=tracking_number,
            order__user_id=user_id,
        )
        .order_by("-created_at")
        .first()
    )

    if not tracking:
        return {
            "success": False,
            "status": "N/A",
            "last_location": "N/A",
            "last_update": "N/A",
            "estimated_delivery": "N/A",
            "delay_reason": "N/A",
        }

    return {
        "success": True,
        "status": tracking.status or "N/A",
        "last_location": tracking.location or "N/A",
        "last_update": (
            f"{(timezone.now() - tracking.created_at).days} days ago"
            if tracking.created_at
            else "N/A"
        ),
        "estimated_delivery": (
            timezone.localtime(
                tracking.estimated_delivery
            ).strftime("%Y-%m-%d %H:%M")
            if tracking.estimated_delivery
            else "N/A"
        ),
        "delay_reason": tracking.delay_reason or "N/A",
    }


def get_customer_risk_profile(user_id):
    """
    Retrieve factual order and refund statistics for risk assessment.

    Refund requests and successfully processed refunds are not
    treated as the same metric.
    """

    refunds = RefoundRequest.objects.filter(user_id=user_id)
    orders = Order.objects.filter(user_id=user_id)

    now = timezone.now()

    recent_refunds = refunds.filter(created_at__gte=now - timedelta(days=90)).count()

    refund_denied = refunds.filter(status=RefoundRequestStatusType.DENIED).count()
    refund_pending = refunds.filter(status=RefoundRequestStatusType.PENDING).count()
    refund_approved = refunds.filter(status=RefoundRequestStatusType.APPROVED).count()
    refund_delivered = refunds.filter(status=RefoundRequestStatusType.DELIVERED).count()
    refund_cancelled = refunds.filter(status=RefoundRequestStatusType.CANCELLED).count()

    total_orders = orders.count()
    total_refund_requests = refunds.count()

    if total_orders:
        refund_request_to_order_ratio = round(
            total_refund_requests / total_orders,
            2,
        )
    else:
        refund_request_to_order_ratio = 0

    return {
        "user_id": user_id,

        "total_orders": total_orders,

        "total_refund_requests": total_refund_requests,

        "recent_90_days_refund_requests": recent_refunds,

        "refund_requests_by_status": {
            "denied": refund_denied,
            "pending": refund_pending,
            "approved": refund_approved,
            "delivered": refund_delivered,
            "cancelled": refund_cancelled,
        },

        "refund_request_to_order_ratio": (
            refund_request_to_order_ratio
        ),

        "important_note": (
            "The ratio represents refund requests divided by orders. "
            "It does not represent successfully processed refunds. "
            "Denied requests must not be interpreted as successful refunds."
        ),
    }


# wrapper function
def rag_knowledge(query):
    result = search_knowledge_base(query)
    return {"result": result}
