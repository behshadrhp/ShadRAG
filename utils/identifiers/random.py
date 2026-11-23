import secrets
from django.utils import timezone

def unique_truck_number_string():
    date = timezone.now()

    year = date.strftime("%y")
    month = date.strftime("%m")
    number = f"{secrets.randbelow(1000000):06d}"

    return f"TRK{year}{month}{number}"
