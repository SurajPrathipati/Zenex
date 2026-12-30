"""Lightweight concurrent load/latency smoke test against the FastAPI ASGI app."""
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

from app.main import app


def main(total_requests: int = 100, concurrency: int = 10) -> None:
    def hit(_: int) -> tuple[int, float]:
        with TestClient(app) as client:
            t0 = time.perf_counter()
            resp = client.get("/api/v1/health/live")
            return resp.status_code, (time.perf_counter() - t0) * 1000

    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        results = list(pool.map(hit, range(total_requests)))

    statuses = [s for s, _ in results]
    latencies = [ms for _, ms in results]
    ok = sum(1 for s in statuses if s == 200)
    print(f"Requests: {total_requests} | OK: {ok} | Errors: {total_requests - ok}")
    print(
        f"Latency (ms): min={min(latencies):.2f} avg={statistics.mean(latencies):.2f} "
        f"p95={sorted(latencies)[int(len(latencies)*0.95)]:.2f} max={max(latencies):.2f}"
    )


if __name__ == "__main__":
    main()
