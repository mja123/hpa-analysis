import hashlib
import os
import time
import uuid

from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="payments-service")

# Coste de CPU por request (iteraciones de hashing). Ajustable por env.
WORK_ITERATIONS = int(os.getenv("WORK_ITERATIONS", "8000"))


def cpu_work(iterations: int) -> str:
    """Loop CPU-bound (sha256 encadenado) para generar uso de CPU medible."""
    digest = b"payments"
    for _ in range(iterations):
        digest = hashlib.sha256(digest).digest()
    return digest.hex()


class PaymentRequest(BaseModel):
    amount: float = 0.0
    currency: str = "USD"


@app.get("/")
def read_root():
    return {"message": "Responding from payments service."}


@app.get("/healthz")
def healthz():
    return {"status": "ok", "service": "payments"}


@app.post("/pay")
def pay(req: PaymentRequest | None = None):
    """Simula la verificación de un pago (trabajo CPU-bound)."""
    checksum = cpu_work(WORK_ITERATIONS)
    amount = req.amount if req else 0.0
    return {
        "service": "payments",
        "transaction_id": str(uuid.uuid4()),
        "amount": amount,
        "status": "approved",
        "checksum": checksum,
    }


@app.get("/work")
def work(iterations: int | None = None):
    n = iterations if iterations is not None else WORK_ITERATIONS
    start = time.perf_counter()
    checksum = cpu_work(n)
    return {
        "service": "payments",
        "iterations": n,
        "checksum": checksum,
        "elapsed_ms": round((time.perf_counter() - start) * 1000, 2),
    }
