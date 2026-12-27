"""What the iPhone shortcut lets through. A one-time password never opens the app."""
import re

from tests.pay_messages import GENUINE, NEVER
from tools.make_shortcut import CODE, PAYMENT


def test_real_payments_pass_with_their_advice():
    for text, *_ in GENUINE:
        assert re.match(PAYMENT, text), text


def test_a_code_never_passes():
    codes = [text for text in NEVER if re.search(CODE + r".*\d{4}|\d{4,8}\b.*" + CODE, text, re.I | re.S)]
    assert len(codes) >= 15
    for text in codes:
        assert not re.match(PAYMENT, text), text


def test_a_long_message_does_not_hold_it_up():
    for part in ("never share ", "OTP ", "OTP न ", "do not share otp ", "paid "):
        re.match(PAYMENT, part * 400)
