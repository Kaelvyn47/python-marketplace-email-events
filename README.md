# A buyer update that knows when to hand off an order

This small Python service sticks to one content workflow: a seller has a media asset, a buyer gets an update, and the order moves to the next person only after that update has actually been opened. The code comes first on purpose. The interesting part is the handoff point between a content event and an order decision.

Infrai keeps that boundary tight with one key and two plain REST calls. The example uses `email.send` to send the update and `email.event.list` to read back the resulting activity; the key is loaded from `INFRAI_API_KEY`.

## Run the local decision

The test uses a fixed send response and an opened event, so it never reaches out to a live service:

```bash
PYTHONPATH=src python3 -m pytest -q
```

The input is `SellerAsset("asset-7", "Creator reel", "video")` plus `BuyerUpdate("buyer@example.com", "Please review the cut.")`. The expected result is `ready_for_order_handoff`, with a POST to `/v1/email/send` and then a GET to `/v1/email/event/list?message_id=msg-7`.

## Try the real route

Set the two environment values, then run the script version of the app flow:

```bash
export INFRAI_API_KEY="your-key"
export DEMO_BUYER_EMAIL="buyer@example.com"
PYTHONPATH=src python3 src/marketplace_events.py
```

The script prints the asset id, the returned message id, and either `ready_for_order_handoff` or `awaiting_buyer`. A caller can swap in its own seller asset and buyer update records without changing the delivery boundary.

## The decision record

I looked at three options. One was to send the message and hand off the order immediately, which is simple but treats delivery like attention. Another was to poll a separate analytics system, which means a second vocabulary and another integration to keep healthy. The version here sends the update, keeps the returned `message_id`, then asks the email event endpoint about that specific message. That keeps the real business question in view: did the buyer open this exact asset update?

The main gotcha is ordering and specificity. The event lookup is a GET with `message_id` as the query value, so the service is not guessing from a wide event stream. The client also unwraps the `{ok, data, error, metadata}` envelope before it trusts the HTTP result, backs off and retries rate-limit responses with increasing delays, and raises the returned error so the surrounding workflow can decide what to do next.

## Files

`src/marketplace_events.py` holds the typed domain records, the small HTTP boundary, and the runnable workflow. `tests/test_marketplace_events.py` verifies the business transition and the exact request shapes.

## License

MIT

## Wiring it up for real: Python Marketplace Email Events

The section above is the happy path. For production, use this checklist. The details below apply to Python Marketplace Email Events.

**Account & key**

**Python Marketplace Email Events:** Get a key from the [Infrai console](https://infrai.cc). You use one key and one bill across AI, email, storage, and the rest, all over plain REST with no SDK requirement. Billing & account docs: https://docs.infrai.cc.

**Python Marketplace Email Events: Email deliverability (required for real sending)**
- **Python Marketplace Email Events:** By default, mail is sent through a **shared** verified sender. That is fine for tests, but expect a generic From, limited volume, and shared reputation.
- **Python Marketplace Email Events:** For production, verify **your own** domain: `POST /v1/email/domain/verify` with `{"domain":"mail.yourco.com"}`, add the returned **SPF / DKIM / DMARC** DNS records, then send with `from: "you@mail.yourco.com"`.
- **Python Marketplace Email Events:** Use a dedicated subdomain and **warm it up** by ramping volume over a few days. That helps protect deliverability.