from __future__ import annotations

import os
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException

from .infrai_storage import InfraiError, InfraiStorage
from .payment_receipt import PaymentEvent, ReceiptDecision, ReceiptPolicy


BUCKET = os.environ.get("RECEIPT_BUCKET", "private-payment-receipts")
storage: InfraiStorage | None = None


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    global storage
    storage = InfraiStorage()
    try:
        yield
    finally:
        storage.close()
        storage = None


app = FastAPI(title="Risk-aware receipt links", lifespan=lifespan)
policy = ReceiptPolicy(bucket=BUCKET)


@app.post("/payment-events", response_model=ReceiptDecision)
def handle_payment_event(event: PaymentEvent) -> ReceiptDecision:
    if storage is None:
        raise HTTPException(status_code=503, detail="service is starting")
    try:
        return policy.decide(event, storage)
    except InfraiError as exc:
        caller_status = exc.status_code if 400 <= exc.status_code < 500 else 502
        raise HTTPException(status_code=caller_status, detail={"code": exc.code, "message": str(exc)}) from exc

