from django.db import models
from django.contrib.auth import get_user_model

from utils.identifiers.random import unique_truck_number_string


User = get_user_model()

class Product(models.Model):

    # Initial
    name = models.CharField(max_length=255)
    description = models.TextField(null=True, blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    category = models.CharField(max_length=255)
    in_stock = models.BooleanField(default=True)

    # Timestamp
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class OrderStatusType(models.TextChoices):
    PENDING = "pending", "Pending"
    DISPATCHED = "dispatched", "Dispatched"
    DELIVERED = "delivered", "Delivered"
    CANCELLED = "cancelled", "Cancelled" 


class Order(models.Model):

    # Relations
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="orders")
    product = models.ForeignKey(
        Product, 
        null=True, blank=True,
        related_name="orders",
        on_delete=models.CASCADE, 
    )

    # Initial
    product_name = models.CharField(max_length=255)
    amount = models.DecimalField(max_digits=10, decimal_places=2)

    # Order Status
    status = models.CharField(
        max_length=25, 
        choices=OrderStatusType.choices, 
        default=OrderStatusType.PENDING,
    )

    # Tracking
    trucking_number = models.CharField(max_length=100, default=unique_truck_number_string)

    # Delivery
    delivery = models.TextField(null=True, blank=True)
    carrier = models.CharField(max_length=255, null=True, blank=True)

    # Timestamp
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.product_name


class RefoundRequestStatusType(models.TextChoices):
    PENDING = "pending", "Pending"
    APPROVED = "approved", "Approved"
    DELIVERED = "delivered", "Delivered"
    DENIED = "denied", "Denied"
    CANCELLED = "cancelled", "Cancelled"


class RefoundRequest(models.Model):

    # Relations
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="refound_requests")
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="refound_requests")

    # Initial
    description = models.TextField(null=True, blank=True)
    status = models.CharField(
        max_length=25,
        choices=RefoundRequestStatusType.choices,
        default=RefoundRequestStatusType.PENDING,
    )


    # Timestamp
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Refound for Order #{self.order.id}"
