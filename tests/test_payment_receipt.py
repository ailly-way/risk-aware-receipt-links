from fintech_downloads.payment_receipt import PaymentEvent, ReceiptPolicy


class RecordingStorage:
    def __init__(self, *, found: bool = True) -> None:
        self.found = found
        self.presign_calls: list[dict[str, object]] = []

    def head_object(self, bucket: str, key: str) -> dict[str, object]:
        return {"found": self.found}

    def presign_download(
        self, bucket: str, key: str, *, expires_seconds: int, idempotency_key: str
    ) -> dict[str, object]:
        self.presign_calls.append(
            {
                "bucket": bucket,
                "key": key,
                "expires_seconds": expires_seconds,
                "idempotency_key": idempotency_key,
            }
        )
        return {"url": "https://downloads.example/signed-receipt"}


def payment_event(risk_score: int) -> PaymentEvent:
    return PaymentEvent(
        event_id="evt_123",
        payment_id="pay_456",
        state="settled",
        amount_minor=4200,
        currency="USD",
        risk_score=risk_score,
        receipt_key="receipts/pay_456.pdf",
    )


def test_low_risk_settlement_hands_receipt_to_presigner() -> None:
    storage = RecordingStorage()

    result = ReceiptPolicy(bucket="private-receipts").decide(payment_event(20), storage)

    assert result.action == "deliver"
    assert result.notification.outcome == "link_issued"
    assert result.download_url == "https://downloads.example/signed-receipt"
    assert storage.presign_calls == [
        {
            "bucket": "private-receipts",
            "key": "receipts/pay_456.pdf",
            "expires_seconds": 300,
            "idempotency_key": "evt_123",
        }
    ]


def test_high_risk_settlement_stops_before_private_file_access() -> None:
    storage = RecordingStorage()

    result = ReceiptPolicy(bucket="private-receipts").decide(payment_event(91), storage)

    assert result.action == "review"
    assert result.notification.outcome == "manual_review"
    assert result.download_url is None
    assert storage.presign_calls == []


def test_missing_receipt_is_reported_as_pending() -> None:
    storage = RecordingStorage(found=False)

    result = ReceiptPolicy(bucket="private-receipts").decide(payment_event(20), storage)

    assert result.action == "wait"
    assert result.notification.outcome == "receipt_pending"
    assert storage.presign_calls == []

