from django.utils import timezone

from orders.models import Order, RefoundRequest, Tracking


def get_order_details(order_id):
    try:
        order = Order.objects.get(id=order_id)

        return {
            "order_id": order.id,
            "product_name": order.product_name,
            "amount": str(order.amount),
            "status": order.status,
            "carrier": order.carrier,
            "tracking_number": order.tracking_number,
            "delivery_address": order.delivery,
            "ordered_on": order.created_at.strftime("%d %b %Y"), # 12 May 2026,
            "days_since_order": (timezone.now() - order.created_at).days, # 5
        }
    except Order.DoesNotExist:
        return {
            "error": f"Order #{order_id} not found.",
        }


def get_refund_history(user_id):

    refunds = RefoundRequest.objects.filter(user=user_id).order_by("-created_at")

    history = []

    for refund in refunds:
        history.append(
            {
                "order_id": refund.order.id,
                "product": refund.order.product_name,
                "description": refund.description,
                "status": refund.status,
                "requested_on": refund.created_at.strftime("%d %b %Y"), # 12 May 2026
            }
        )

    return {
        "total_refund_requests": len(history),
        "history": history
    }


def check_delivery_status(tracking_number):

    tracking = Tracking.objects.filter(order__tracking_number=tracking_number).last()

    if not tracking:
        return {
            "status": "N/A",
            "last_location": "N/A",
            "last_update": "N/A",
            "estimated_delivery": "N/A",
            "delay_reason": "N/A",
        }

    return {
        "status": tracking.status or "N/A",
        "last_location": tracking.location or "N/A",
        "last_update": (
            f"{(timezone.now() - tracking.created_at).days} days ago"
            if tracking.created_at else "N/A"
        ),
        "estimated_delivery": (
            timezone.localtime(tracking.estimated_delivery).strftime("%Y-%m-%d %H:%M")
            if tracking.estimated_delivery else "N/A"
        ),
        "delay_reason": tracking.delay_reason or "N/A",
    }
