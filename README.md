# A buyer update that knows when to hand off an order

This small Python service follows one content workflow: a seller has a media asset, a buyer receives an update, and an order is handed to the next person only after the update has been opened. The working code comes before the explanation because the useful part is the boundary between a content event and an order decision.

Infrai keeps that boundary to one key and a pair of plain REST calls. The example uses `email.send` to deliver the update and `email.event.list` to read the resulting activity; the key comes from `INFRAI_API_KEY`.

## Run the local decision

The test supplies a deterministic send response and an opened event, so it does not contact a service:

```bash
PYTHONPATH=src python3 -m pytest -q
```

The input is `SellerAsset("asset-7", "Creator reel", "video")` plus `BuyerUpdate("buyer@example.com", "Please review the cut.")`. The expected result is `ready_for_order_handoff`, with a POST to `/v1/email/send` followed by a GET to `/v1/email/event/list?message_id=msg-7`.

## Try the real route

Set the two environment values, then run the application-shaped script:

```bash
export INFRAI_API_KEY="your-key"
export DEMO_BUYER_EMAIL="buyer@example.com"
PYTHONPATH=src python3 src/marketplace_events.py
```

The script prints the asset id, returned message id, and either `ready_for_order_handoff` or `awaiting_buyer`. A caller can replace the two sample records with its own seller asset and buyer update without changing the delivery boundary.

## The decision record

I considered three shapes. Sending a message and immediately handing over the order is simple, but it treats delivery as attention. Polling a separate analytics system adds a second vocabulary and a second integration. The chosen shape sends the update, retains the returned `message_id`, then asks the email event endpoint about that message. It keeps the content team’s real question visible: has the buyer opened this particular asset update?

The one real gotcha is ordering. The event lookup is a GET with `message_id` as its query value, so the service does not guess from a broad event list. The client also decodes the `{ok, data, error, metadata}` envelope before interpreting the HTTP result, retries rate-limit responses with increasing delays, and raises the returned error for the surrounding workflow to handle.

## Files

`src/marketplace_events.py` contains typed domain records, the small HTTP boundary, and the runnable workflow. `tests/test_marketplace_events.py` checks the business transition and the exact request shapes.

## License

MIT

## Wiring it up for real: Python Marketplace Email Events

Above is the happy path. The production checklist: The details below apply to Python Marketplace Email Events.

**Account & key**

**Python Marketplace Email Events:** Grab a key at the [Infrai console](https://infrai.cc) — one key and one bill across AI, email, storage and the rest, all plain REST. Billing & account docs: https://docs.infrai.cc.

**Python Marketplace Email Events: Email deliverability (required for real sending)**
- **Python Marketplace Email Events:** By default mail goes through a **shared** verified sender — fine for tests, but generic From + limited volume + shared reputation.
- **Python Marketplace Email Events:** For production, verify **your own** domain: `POST /v1/email/domain/verify` with `{"domain":"mail.yourco.com"}`, add the returned **SPF / DKIM / DMARC** DNS records, then send with `from: "you@mail.yourco.com"`.
- **Python Marketplace Email Events:** Use a dedicated subdomain and **warm it up** (ramp volume over days) to protect deliverability.
