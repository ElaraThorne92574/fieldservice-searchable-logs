"""Field-service logging workflow for a storefront operations team."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
from dataclasses import asdict, dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

BASE_URL = "https://api.infrai.cc"
# The concrete capability used by this workflow is logs.ingest.


class InfraiError(RuntimeError):
    def __init__(self, error: dict[str, Any], status: int):
        self.error = error
        self.status = status
        super().__init__(error.get("message") or error.get("code") or "Infrai request rejected")


class InfraiClient:
    def __init__(self, key: str | None = None, opener=urlopen):
        self.key = key or os.environ["INFRAI_API_KEY"]
        self.opener = opener

    def call(self, method: str, path: str, payload: dict[str, Any] | None = None,
             params: dict[str, str] | None = None) -> dict[str, Any]:
        url = f"{BASE_URL}{path}"
        if params:
            url += "?" + urlencode(params)
        body = json.dumps(payload).encode() if payload is not None else None
        request = Request(url, data=body, method=method, headers={
            "Authorization": f"Bearer {self.key}",
            "Content-Type": "application/json",
        })
        for attempt in range(3):
            try:
                response = self.opener(request, timeout=30)
                status = response.status
                raw = response.read()
            except HTTPError as exc:
                status = exc.code
                raw = exc.read()
                response = exc
            except URLError as exc:
                if attempt == 2:
                    raise RuntimeError(f"transport failed: {exc.reason}") from exc
                time.sleep(2**attempt)
                continue
            envelope = json.loads(raw.decode())
            if not envelope.get("ok"):
                raise InfraiError(envelope.get("error") or {}, status)
            if status == 429 and attempt < 2:
                time.sleep(2**attempt)
                continue
            if status >= 500 and attempt < 2:
                time.sleep(2**attempt)
                continue
            return envelope.get("data") or {}
        raise RuntimeError("request retries exhausted")


@dataclass(frozen=True)
class WorkOrder:
    work_order_id: str
    store_id: str
    dispatch_status: str
    photo_urls: list[str]
    technician_follow_up: str


def should_follow_up(order: WorkOrder) -> bool:
    """A missing photo or an open follow-up keeps the job visible to dispatch."""
    return not order.photo_urls or bool(order.technician_follow_up.strip())


def log_work_order(client: InfraiClient, order: WorkOrder) -> dict[str, Any]:
    event = {
        "level": "info",
        "message": f"Work order {order.work_order_id} for {order.store_id}: {order.dispatch_status}",
        "event": "field_service.work_order",
        "work_order_id": order.work_order_id,
        "store_id": order.store_id,
        "dispatch_status": order.dispatch_status,
        "photo_urls": order.photo_urls,
        "technician_follow_up": order.technician_follow_up,
        "needs_follow_up": should_follow_up(order),
    }
    return client.call("POST", "/v1/logs/ingest", {"entries": [event], "idempotency_key": order.work_order_id})


def search_work_orders(client: InfraiClient, store_id: str) -> dict[str, Any]:
    return client.call("GET", "/v1/logs/search", params={"q": f"store_id:{store_id}"})


def verify_webhook(raw_body: bytes, signature: str, secret: str) -> bool:
    expected = hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


def demo() -> None:
    client = InfraiClient()
    order = WorkOrder("WO-1042", "store-shanghai-7", "technician_complete", ["photo-1042-before", "photo-1042-after"], "")
    print("account:", client.call("GET", "/v1/account/whoami"))
    print("ingested:", log_work_order(client, order))
    print("search:", search_work_orders(client, order.store_id))
    print("follow_up:", should_follow_up(order))


if __name__ == "__main__":
    demo()
