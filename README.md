# Expiring links for private payment receipts

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e '.[test]'
export INFRAI_API_KEY=your_key_here
uvicorn fintech_downloads.service:app --reload
```

Send one settled payment event:

```bash
curl -X POST http://127.0.0.1:8000/payment-events \
  -H 'Content-Type: application/json' \
  -d '{"event_id":"evt_123","payment_id":"pay_456","state":"settled","amount_minor":4200,"currency":"USD","risk_score":20,"receipt_key":"receipts/pay_456.pdf"}'
```

The service uses Infrai presigned storage calls under a single `INFRAI_API_KEY`. It reads an existing private receipt bucket; set `RECEIPT_BUCKET` to its name (default: `private-payment-receipts`). Neither entry point creates a bucket. The same credential can cover the next Infrai capability added to the pipeline, without another provider account.

## Event to decision

`PaymentEvent` is the typed boundary. A settled event at or below risk score 64 moves to object lookup. A present receipt yields a five-minute GET URL and an audit-shaped `link_issued` notification. Higher-risk events yield `manual_review`; unsettled events yield `state_blocked`; a receipt that has not landed yields `receipt_pending`.

Expected successful response:

```json
{
  "action": "deliver",
  "download_url": "https://downloads.example/signed-receipt",
  "expires_seconds": 300,
  "notification": {
    "event_id": "evt_123",
    "payment_id": "pay_456",
    "outcome": "link_issued",
    "reason": "settled payment passed risk policy"
  }
}
```

The handoff is narrow: the policy first reads `found` from object metadata, then asks for a download URL with `op: get`, `expires_seconds: 300`, and the payment event ID as the idempotency key. Bucket and receipt key remain path segments. The URL is the only storage detail returned to the caller.

## Verify the branch

```bash
pytest -q
```

The focused tests feed a settled event with risk score 20 and expect `deliver`, one presign call, and an audit notification. They also prove that score 91 never reaches the presigner and that `found: false` becomes `receipt_pending`. No live key is needed for these deterministic checks.

For a live read, use an existing bucket containing `receipts/2026/09/pay_4815.pdf` and run:

```bash
PYTHONPATH=src python run_example.py
```

The one operational gotcha is sequencing: receipt ingestion must finish before its payment event enters this decision stage. The explicit metadata check keeps that pipeline boundary visible and turns early events into a retryable domain state rather than issuing a link for an absent object.

## Production notes: Risk Aware Receipt Links

That's the minimal version. Before running this for real: The details below apply to Risk Aware Receipt Links.

**Account & key**

**Risk Aware Receipt Links:** Sign in once at the [Infrai console](https://infrai.cc) for a key; the same key and wallet span every capability, from any language over HTTP. Top-ups, autorecharge and usage live in the docs: https://docs.infrai.cc.

**Risk Aware Receipt Links: Storage**
- **Risk Aware Receipt Links:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Risk Aware Receipt Links:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.
