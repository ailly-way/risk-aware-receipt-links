from __future__ import annotations

import json
import os

from fintech_downloads.infrai_storage import InfraiStorage
from fintech_downloads.payment_receipt import PaymentEvent, ReceiptPolicy


def main() -> None:
    storage = InfraiStorage()
    bucket = os.environ.get("RECEIPT_BUCKET", "private-payment-receipts")
    event = PaymentEvent(
        event_id="evt_20260905_001",
        payment_id="pay_4815",
        state="settled",
        amount_minor=129900,
        currency="USD",
        risk_score=18,
        receipt_key="receipts/2026/09/pay_4815.pdf",
    )
    try:
        result = ReceiptPolicy(bucket=bucket).decide(event, storage)
        print(json.dumps(result.model_dump(), indent=2))
    finally:
        storage.close()


if __name__ == "__main__":
    main()

