import hashlib
import os
import time

from fastapi import FastAPI

app = FastAPI(title="catalog-service")

# Coste de CPU por request (iteraciones de hashing). Ajustable por env.
WORK_ITERATIONS = int(os.getenv("WORK_ITERATIONS", "8000"))

PRODUCTS = [
    {"id": 1, "name": "Keyboard", "price": 25.0},
    {"id": 2, "name": "Mouse", "price": 15.0},
    {"id": 3, "name": "Monitor", "price": 180.0},
    {"id": 4, "name": "Headset", "price": 60.0},
    {"id": 5, "name": "Webcam", "price": 45.0},
]


def cpu_work(iterations: int) -> str:
    """Loop CPU-bound (sha256 encadenado) para generar uso de CPU medible."""
    digest = b"catalog"
    for _ in range(iterations):
        digest = hashlib.sha256(digest).digest()
    return digest.hex()


@app.get("/")
def read_root():
    return {"message": "Responding from catalog service."}


@app.get("/healthz")
def healthz():
    return {"status": "ok", "service": "catalog"}


@app.get("/products")
def list_products(iterations: int | None = None):
    """Devuelve el catálogo haciendo un poco de trabajo CPU-bound."""
    n = iterations if iterations is not None else WORK_ITERATIONS
    checksum = cpu_work(n)
    return {"service": "catalog", "products": PRODUCTS, "checksum": checksum}


@app.get("/work")
def work(iterations: int | None = None):
    n = iterations if iterations is not None else WORK_ITERATIONS
    start = time.perf_counter()
    checksum = cpu_work(n)
    return {
        "service": "catalog",
        "iterations": n,
        "checksum": checksum,
        "elapsed_ms": round((time.perf_counter() - start) * 1000, 2),
    }
