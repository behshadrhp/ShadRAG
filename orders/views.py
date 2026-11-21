from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required

from orders.models import Order, RefoundRequest


@login_required
def orders_list(request):

    user = request.user
    orders = Order.objects.filter(user=user)

    context = {"orders": orders}

    return render(request, "orders/order_list.html", context)


@login_required
def orders_detail(request, order_id):

    user = request.user
    order = get_object_or_404(Order, id=order_id)
    refunds = RefoundRequest.objects.filter(order=order)
    print(refunds)

    context = {
        "order": order,
        "refunds": refunds,
    }

    return render(request, "orders/order_detail.html", context)
