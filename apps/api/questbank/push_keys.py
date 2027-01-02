"""Make the key that signs our push messages. Once per environment.

python -m questbank.push_keys

A new key later means that every device has to turn reminders on again.
"""

import base64

from py_vapid import Vapid02


def new_key() -> str:
    key = Vapid02()
    key.generate_keys()
    number = key.private_key.private_numbers().private_value
    return base64.urlsafe_b64encode(number.to_bytes(32, "big")).rstrip(b"=").decode()


if __name__ == "__main__":
    print(f"VAPID_PRIVATE_KEY={new_key()}")
