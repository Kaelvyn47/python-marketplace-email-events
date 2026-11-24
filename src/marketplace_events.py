"""Marketplace campaign workflow: publish an asset, notify a buyer, hand off on open."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail
        self.status = status


@dataclass(frozen=True)
class SellerAsset:
    asset_id: str
    title: str
    format: str


@dataclass(frozen=True)
class BuyerUpdate:
    buyer_email: str
    note: str


@dataclass(frozen=True)
class Handoff:
    asset_id: str
    message_id: str
    status: str


class InfraiClient:
    """Small REST boundary that decodes the service envelope before status handling."""

    def __init__(self, key: str | None = None, transport: Callable[..., tuple[int, dict[str, Any]]] | None = None) -> None:
        self.key = key or os.environ["INFRAI_API_KEY"]
        self.transport = transport or self._request

    def _request(self, method: str, path: str, body: dict[str, Any] | None = None, query: dict[str, str] | None = None) -> tuple[int, dict[str, Any]]:
        url = "https://api.infrai.cc" + path
        if query:
            url += "?" + urlencode(query)
        request = Request(url, method=method, headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"})
        payload = json.dumps(body).encode() if body is not None else None
        try:
            with urlopen(request, data=payload, timeout=20) as response:
                return response.status, json.loads(response.read())
        except HTTPError as error:
            return error.code, json.loads(error.read())
        except URLError as error:
            raise RuntimeError(f"transport error: {error.reason}") from error

    def _call(self, method: str, path: str, body: dict[str, Any] | None = None, query: dict[str, str] | None = None) -> Any:
        for attempt in range(3):
            status, envelope = self.transport(method, path, body, query)
            if status == 429:
                time.sleep(2 ** attempt)
                continue
            if not envelope.get("ok"):
                error = envelope.get("error", {})
                raise InfraiError(str(error.get("code", "REQUEST_FAILED")), error, status)
            return envelope.get("data")
        raise InfraiError("RATE_LIMITED", {}, 429)

    def send_update(self, update: BuyerUpdate, subject: str, html: str) -> dict[str, Any]:
        return self._call("POST", "/v1/email/send", {"to": update.buyer_email, "subject": subject, "html": html})

    def list_events(self, message_id: str) -> Any:
        return self._call("GET", "/v1/email/event/list", query={"message_id": message_id})


class EmailGateway:
    def __init__(self, client: InfraiClient) -> None:
        self.client = client

    def send(self, update: BuyerUpdate, asset: SellerAsset) -> str:
        response = self.client.send_update(update, f"New edit: {asset.title}", f"<p>{update.note}</p>")
        return str(response["message_id"])


class InfraiNamespace:
    def __init__(self, client: InfraiClient) -> None:
        self.email = EmailGateway(client)


def handoff_after_open(client: InfraiClient, asset: SellerAsset, update: BuyerUpdate) -> Handoff:
    """The business decision: an opened buyer update is ready for order handoff."""
    infrai = InfraiNamespace(client)
    message_id = infrai.email.send(update, asset)
    events = client.list_events(message_id)
    opened = any(str(event.get("type", "")).lower() == "open" for event in (events or []))
    return Handoff(asset.asset_id, message_id, "ready_for_order_handoff" if opened else "awaiting_buyer")


def main() -> None:
    recipient = os.environ.get("DEMO_BUYER_EMAIL")
    if not recipient:
        raise SystemExit("set DEMO_BUYER_EMAIL before running the demo")
    result = handoff_after_open(
        InfraiClient(),
        SellerAsset("asset-42", "Spring cover kit", "video"),
        BuyerUpdate(recipient, "The preview is ready for your review."),
    )
    print(json.dumps(result.__dict__, indent=2))


if __name__ == "__main__":
    main()
