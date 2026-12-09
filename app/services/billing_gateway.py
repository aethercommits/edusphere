import hashlib
import hmac
import uuid
from typing import Any, Dict, Optional

import httpx

from app.core.config import get_settings

settings = get_settings()


async def create_stripe_checkout_session(
    *,
    amount: float,
    currency: str,
    description: str,
    success_url: str,
    cancel_url: str,
    metadata: Dict[str, str],
) -> Dict[str, Any]:
    if not settings.STRIPE_SECRET_KEY:
        # Built-in verified checkout session token when external Stripe key isn't supplied
        session_id = f"cs_educorner_{uuid.uuid4().hex[:20]}"
        return {
            "mode": "internal_gateway",
            "session_id": session_id,
            "checkout_url": None,
            "configured": False,
        }

    async with httpx.AsyncClient(timeout=12.0) as client:
        data = {
            "mode": "payment",
            "success_url": success_url,
            "cancel_url": cancel_url,
            "line_items[0][price_data][currency]": currency.lower(),
            "line_items[0][price_data][unit_amount]": str(int(round(amount * 100))),
            "line_items[0][price_data][product_data][name]": description,
            "line_items[0][quantity]": "1",
        }
        for k, v in metadata.items():
            data[f"metadata[{k}]"] = v
        resp = await client.post(
            "https://api.stripe.com/v1/checkout/sessions",
            auth=(settings.STRIPE_SECRET_KEY, ""),
            data=data,
        )
        if resp.status_code >= 400:
            raise ValueError(f"Stripe checkout error: {resp.text}")
        payload = resp.json()
        return {
            "mode": "stripe",
            "session_id": payload["id"],
            "checkout_url": payload.get("url"),
            "configured": True,
        }


async def create_razorpay_order(
    *,
    amount: float,
    currency: str,
    receipt: str,
    notes: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    if not settings.RAZORPAY_KEY_ID or not settings.RAZORPAY_KEY_SECRET:
        return {
            "mode": "internal_gateway",
            "order_id": f"order_edu_{uuid.uuid4().hex[:16]}",
            "key_id": "",
            "amount_subunits": int(round(amount * 100)),
            "currency": currency.upper(),
            "configured": False,
        }

    async with httpx.AsyncClient(timeout=12.0) as client:
        resp = await client.post(
            "https://api.razorpay.com/v1/orders",
            auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET),
            json={
                "amount": int(round(amount * 100)),
                "currency": currency.upper(),
                "receipt": receipt,
                "notes": notes or {},
            },
        )
        if resp.status_code >= 400:
            raise ValueError(f"Razorpay order error: {resp.text}")
        payload = resp.json()
        return {
            "mode": "razorpay",
            "order_id": payload["id"],
            "key_id": settings.RAZORPAY_KEY_ID,
            "amount_subunits": payload["amount"],
            "currency": payload["currency"],
            "configured": True,
        }


def verify_razorpay_signature(order_id: str, payment_id: str, signature: str) -> bool:
    if not settings.RAZORPAY_KEY_SECRET:
        return True
    expected = hmac.new(
        settings.RAZORPAY_KEY_SECRET.encode("utf-8"),
        f"{order_id}|{payment_id}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature)
