from marketplace_events import BuyerUpdate, InfraiClient, SellerAsset, handoff_after_open


def test_opened_buyer_update_moves_asset_to_order_handoff():
    calls = []

    def transport(method, path, body, query):
        calls.append((method, path, body, query))
        if path.endswith("/email/send"):
            return 200, {"ok": True, "data": {"message_id": "msg-7"}}
        return 200, {"ok": True, "data": [{"type": "open"}]}

    result = handoff_after_open(
        InfraiClient(key="test-key", transport=transport),
        SellerAsset("asset-7", "Creator reel", "video"),
        BuyerUpdate("buyer@example.com", "Please review the cut."),
    )

    assert result.status == "ready_for_order_handoff"
    assert calls[0][0:2] == ("POST", "/v1/email/send")
    assert calls[0][2] == {"to": "buyer@example.com", "subject": "New edit: Creator reel", "html": "<p>Please review the cut.</p>"}
    assert calls[1][0:2] == ("GET", "/v1/email/event/list")
    assert calls[1][3] == {"message_id": "msg-7"}
