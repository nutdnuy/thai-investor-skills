"""Finite, bounded numbers and public error codes shared by the adapters."""

from decimal import Decimal, InvalidOperation
import re


class BrokerError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def amount(value) -> str:
    if isinstance(value, bool) or not isinstance(value, (str, Decimal, float, int)):
        raise BrokerError("INVALID_RESPONSE")
    raw = str(value)
    if not re.fullmatch(r"-?[0-9]{1,32}(?:\.[0-9]{1,32})?(?:[eE][+-]?[0-9]{1,3})?", raw):
        raise BrokerError("INVALID_RESPONSE")
    try:
        number = Decimal(raw)
    except InvalidOperation:
        raise BrokerError("INVALID_RESPONSE") from None
    if not number.is_finite() or number.adjusted() >= 32 or number.as_tuple().exponent < -32:
        raise BrokerError("INVALID_RESPONSE")
    return format(number, "f")
