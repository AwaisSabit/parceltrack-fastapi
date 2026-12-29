"""Tracking codes with a check digit.

Format: ``PT-XXXXXXXX-C`` where XXXXXXXX is an eight digit serial and C is
a check digit computed from the serial. The check digit lets the public
tracking endpoint reject a mistyped code before touching the database.
"""

import re
import secrets

_CODE_RE = re.compile(r"^PT-(\d{8})-(\d)$")


def check_digit(serial: str) -> str:
    """Weighted-sum check digit for an eight digit serial string."""
    if len(serial) != 8 or not serial.isdigit():
        raise ValueError("serial must be exactly eight digits")
    total = sum(int(digit) * (index + 1) for index, digit in enumerate(serial))
    return str(total % 10)


def code_for_serial(serial: int | str) -> str:
    """Build a full tracking code from a serial number or digit string."""
    digits = str(serial).zfill(8)
    if len(digits) != 8 or not digits.isdigit():
        raise ValueError("serial must fit in eight digits")
    return f"PT-{digits}-{check_digit(digits)}"


def generate_tracking_code() -> str:
    """Generate a random tracking code (uniqueness is checked by caller)."""
    serial = secrets.randbelow(90_000_000) + 10_000_000
    return code_for_serial(serial)


def normalise_code(raw: str) -> str:
    """Trim and upper-case a code typed by a customer."""
    return (raw or "").strip().upper()


def is_valid_code(raw: str) -> bool:
    """True when the format matches and the check digit is correct."""
    match = _CODE_RE.match(normalise_code(raw))
    if not match:
        return False
    serial, check = match.groups()
    return check_digit(serial) == check
