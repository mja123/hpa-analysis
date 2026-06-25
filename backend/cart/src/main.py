import hashlib
import os
import time

import httpx
from fastapi import FastAPI, HTTPException

app = FastAPI(title="cart-service")

# Coste de CPU local por request (iteraciones de hashing). Ajustable por env.
WORK_ITERATIONS = int(os.getenv("WORK_ITERATIONS", "4000"))

# URLs de las dependencias (DNS de Kubernetes por defecto).
CATALOG_URL = os.getenv("CATALOG_URL", "http://catalog-service:8000")
PAYMENTS_URL = os.getenv("PAYMENTS_URL", "http://payments-service:8000")

# Timeout para llamadas a dependencias.
DEP_TIMEOUT = float(os.getenv("DEP_TIMEOUT", "10.0"))

_client = httpx.Client(timeout=DEP_TIMEOUT)


def cpu_work(iterations: int) -> str:
    """Loop CPU-bound (sha256 encadenado) para generar uso de CPU medible."""
    digest = b"cart"
    for _ in range(iterations):
        digest = hashlib.sha256(digest).digest()
    return digest.hex()


@app.get("/")
def read_root():
    return {"message": "Responding from cart service."}


@app.get("/healthz")
def healthz():
    return {"status": "ok", "service": "cart"}


@app.post("/checkout")
def checkout():
    """Flujo principal: consume CPU local y llama a catalog y payments."""
    start = time.perf_counter()
    local_checksum = cpu_work(WORK_ITERATIONS)

    try:
        catalog_resp = _client.get(f"{CATALOG_URL}/products")
        catalog_resp.raise_for_status()
        payment_resp = _client.post(f"{PAYMENTS_URL}/pay", json={"amount": 245.0})
        payment_resp.raise_for_status()
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"dependency error: {exc}")

    products = catalog_resp.json().get("products", [])
    payment = payment_resp.json()
    return {
        "service": "cart",
        "items": len(products),
        "checksum": local_checksum,
        "payment_status": payment.get("status"),
        "transaction_id": payment.get("transaction_id"),
        "elapsed_ms": round((time.perf_counter() - start) * 1000, 2),
    }


@app.get("/work")
def work(iterations: int | None = None):
    n = iterations if iterations is not None else WORK_ITERATIONS
    start = time.perf_counter()
    checksum = cpu_work(n)
    return {
        "service": "cart",
        "iterations": n,
        "checksum": checksum,
        "elapsed_ms": round((time.perf_counter() - start) * 1000, 2),
    }
