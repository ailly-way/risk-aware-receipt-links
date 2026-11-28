from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, Field


class PaymentEvent(BaseModel):
    event_id: str = Field(min_length=1, max_length=100)
    payment_id: str = Field(min_length=1, max_length=100)
    state: Literal["settled", "pending", "reversed"]
    amount_minor: int = Field(gt=0)
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    risk_score: int = Field(ge=0, le=100)
    receipt_key: str = Field(min_length=1, max_length=500)


class AuditNotification(BaseModel):
    event_id: str
    payment_id: str
    outcome: Literal["link_issued", "manual_review", "receipt_pending", "state_blocked"]
    reason: str


class ReceiptDecision(BaseModel):
    action: Literal["deliver", "review", "wait", "deny"]
    download_url: str | None = None
    expires_seconds: int | None = None
    notification: AuditNotification


@dataclass(frozen=True)
class ReceiptPolicy:
    bucket: str
    risk_limit: int = 64
    link_ttl_seconds: int = 300

    def decide(self, event: PaymentEvent, storage: Any) -> ReceiptDecision:
        if event.state != "settled":
            return self._result(event, "deny", "state_blocked", "payment is not settled")
        if event.risk_score > self.risk_limit:
            return self._result(event, "review", "manual_review", "risk score exceeds policy")

        object_state = storage.head_object(self.bucket, event.receipt_key)
        if not object_state.get("found", False):
            return self._result(event, "wait", "receipt_pending", "receipt has not landed")

        signed = storage.presign_download(
            self.bucket,
            event.receipt_key,
            expires_seconds=self.link_ttl_seconds,
            idempotency_key=event.event_id,
        )
        return ReceiptDecision(
            action="deliver",
            download_url=str(signed["url"]),
            expires_seconds=self.link_ttl_seconds,
            notification=AuditNotification(
                event_id=event.event_id,
                payment_id=event.payment_id,
                outcome="link_issued",
                reason="settled payment passed risk policy",
            ),
        )

    @staticmethod
    def _result(
        event: PaymentEvent,
        action: Literal["review", "wait", "deny"],
        outcome: Literal["manual_review", "receipt_pending", "state_blocked"],
        reason: str,
    ) -> ReceiptDecision:
        return ReceiptDecision(
            action=action,
            notification=AuditNotification(
                event_id=event.event_id,
                payment_id=event.payment_id,
                outcome=outcome,
                reason=reason,
            ),
        )
