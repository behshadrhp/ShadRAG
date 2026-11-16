import string
import secrets

_UPPERCASE = string.ascii_uppercase
_DIGITS = string.digits


def unique_truck_number_string():
    """
    This function is for generate big unique slug.
    format --> AABB001122
    """
    letters = [secrets.choice(_UPPERCASE) for _ in range(4)]
    numbers = [secrets.choice(_DIGITS) for _ in range(6)]
    return f"{''.join(letters)}{''.join(numbers)}"
