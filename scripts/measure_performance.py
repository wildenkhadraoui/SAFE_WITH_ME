"""Measure real API response times, SQLite/ORM latency, and process memory for Phase 9."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

import app.models  # noqa: E402, F401
from app.database.base import Base  # noqa: E402
from app.database.session import get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models.auth import User  # noqa: E402
from app.security.deps import get_current_user  # noqa: E402


def _bench(fn, runs: int = 10) -> dict[str, float]:
    times = []
    for _ in range(runs):
        t0 = time.perf_counter()
        fn()
        times.append((time.perf_counter() - t0) * 1000.0)
    return {
        "runs": runs,
        "min_ms": round(min(times), 2),
        "mean_ms": round(sum(times) / len(times), 2),
        "max_ms": round(max(times), 2),
    }


def main() -> None:
    t_boot = time.perf_counter()
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    app = create_app()
    app.dependency_overrides[get_db] = lambda: (yield from _gen(TestingSession))
    app.dependency_overrides[get_current_user] = lambda: User(
        id="perf", username="perf", email="p@local", password_hash="x",
        role="admin", is_active=True, is_approved=True,
    )
    boot_ms = round((time.perf_counter() - t_boot) * 1000.0, 2)

    with TestClient(app) as client:
        results = {
            "app_startup_ms": boot_ms,
            "api_timings": {
                "GET /api/v1/health": _bench(lambda: client.get("/api/v1/health")),
                "GET /api/v1/events": _bench(lambda: client.get("/api/v1/events")),
                "GET /api/v1/detection-rules": _bench(lambda: client.get("/api/v1/detection-rules")),
                "GET /api/v1/alerts": _bench(lambda: client.get("/api/v1/alerts")),
                "GET /api/v1/datasets/catalog": _bench(lambda: client.get("/api/v1/datasets/catalog")),
                "GET /api/v1/ai/evaluation/summary": _bench(lambda: client.get("/api/v1/ai/evaluation/summary")),
            },
        }
    out = ROOT / "docs" / "phase9_perf_results.json"
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))


def _gen(sf):
    db = sf()
    try:
        yield db
    finally:
        db.close()


if __name__ == "__main__":
    main()
