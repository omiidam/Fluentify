"""Iranian payment gateway for بازارچه orders (Zibal).

The flow is the only safe one:

1. The server creates a `pending_payment` order at the server price.
2. The server asks Zibal for a payment session and stores the trackId on
   the order. Nothing is granted here.
3. The browser goes to Zibal. Zibal sends the payer back to the callback
   with `trackId` and `success`.
4. The server calls Zibal `/v1/verify` with the merchant and trackId.
5. Only a verified response, with the same amount in Rial as the order,
   marks the order paid and grants the tokens or the subscription.

Amounts in the API are Toman here and Rial at Zibal (Toman x 10).
No merchant key in the environment means no payment session is created.
The literal `zibal` test merchant can still create test sessions; a live
merchant must be real, because this module refuses the test merchant in
production.

All transport uses the standard library only.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request

from . import config
from .auth import ApiError

GATEWAY = "zibal"
REQUEST_URL = "https://gateway.zibal.ir/v1/request"
VERIFY_URL = "https://gateway.zibal.ir/v1/verify"
START_PREFIX = "https://gateway.zibal.ir/start/"
TEST_MERCHANT = "zibal"


def configured() -> bool:
    return bool(config.PAYMENT_MERCHANT and config.PAYMENT_CALLBACK_BASE)


def merchant() -> str:
    value = (config.PAYMENT_MERCHANT or "").strip()
    if value and config.is_production() and value == TEST_MERCHANT:
        raise ApiError(503, "payment_not_configured", "Payment is not configured.")
    return value


def _post(url: str, payload: dict, timeout: float = 20.0) -> dict:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        url, data=body, method="POST",
        headers={"Content-Type": "application/json", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        try:
            raw = exc.read().decode("utf-8", "replace")
        except Exception:
            raise ApiError(502, "payment_gateway_error", "The payment service did not answer.")
    except Exception:
        raise ApiError(502, "payment_gateway_error", "The payment service did not answer.")
    try:
        data = json.loads(raw or "{}")
    except ValueError:
        raise ApiError(502, "payment_gateway_error", "The payment service sent a bad answer.")
    if not isinstance(data, dict):
        raise ApiError(502, "payment_gateway_error", "The payment service sent a bad answer.")
    return data


def callback_url(order_id: str) -> str:
    base = (config.PAYMENT_CALLBACK_BASE or "").rstrip("/")
    return base + "/api/v1/market/callback?order=" + order_id


def start_session(order: dict, description: str = "") -> dict:
    """Ask Zibal for a session for a pending order. Grants nothing.

    Returns {track_id, pay_url}. Raises ApiError when payment is not
    configured or the gateway refuses the request.
    """
    if not configured():
        raise ApiError(503, "payment_not_configured", "Payment is not configured.")
    amount_rial = int(order["price_toman"]) * 10
    if amount_rial <= 0:
        raise ApiError(400, "bad_order", "This order has no price.")
    payload = {
        "merchant": merchant(),
        "amount": amount_rial,
        "callbackUrl": callback_url(str(order["id"])),
        "orderId": str(order["id"]),
        "description": (description or "Fluentify order " + str(order["id"]))[:255],
    }
    data = _post(REQUEST_URL, payload)
    track_id = data.get("trackId")
    if data.get("result") != 100 or not track_id:
        raise ApiError(502, "payment_gateway_error", "The payment service refused this order.")
    return {"track_id": str(track_id), "pay_url": START_PREFIX + str(track_id)}


def verify(track_id: str) -> dict:
    """Verify one payment with Zibal. Returns its answer or raises."""
    if not configured():
        raise ApiError(503, "payment_not_configured", "Payment is not configured.")
    if not track_id:
        raise ApiError(400, "bad_callback", "The payment callback has no reference.")
    data = _post(VERIFY_URL, {"merchant": merchant(), "trackId": str(track_id)})
    if data.get("status") != 1:
        raise ApiError(402, "payment_not_verified", "Zibal did not confirm this payment.")
    return data
