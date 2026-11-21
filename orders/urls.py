from django.urls import path, include

from orders.views import orders_list, orders_detail


urlpatterns = [
    path("", orders_list, name="orders_list"),
    path("<int:order_id>/", orders_detail, name="order_detail"),
]
