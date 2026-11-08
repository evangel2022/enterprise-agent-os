from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable

import httpx
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.config import AppSettings
from app.schemas.common import utc_now
from app.schemas.health import DependencyCheck, LivenessData, ReadinessData

logger = logging.getLogger(__name__)

Probe = Callable[[], Awaitable[None]]


class HealthService:
    """Performs real dependency probes. No status is ever hard-coded as healthy."""

    def __init__(
        self,
        *,
        engine: AsyncEngine,
        redis_url: str,
        opa_url: str,
        timeout_seconds: float,
        settings: AppSettings,
    ) -> None:
        self._engine = engine
        self._redis_url = redis_url
        self._opa_url = opa_url
        self._timeout_seconds = timeout_seconds
        self._settings = settings

    def liveness(self) -> LivenessData:
        return LivenessData(
            service="enterprise-agent-os-api",
            version=self._settings.app_version,
            environment=self._settings.environment,
            timestamp=utc_now(),
        )

    async def readiness(self) -> ReadinessData:
        probes: list[tuple[str, Probe, str]] = [
            ("postgresql", self._probe_postgresql, "PostgreSQL accepted a SELECT 1 query."),
            ("redis", self._probe_redis, "Redis replied to PING."),
            ("opa", self._probe_opa, "OPA health endpoint returned HTTP 200."),
        ]
        checks = await asyncio.gather(
            *(self._run_probe(name, probe, detail) for name, probe, detail in probes)
        )
        is_ready = all(check.status == "up" for check in checks)
        return ReadinessData(
            status="ready" if is_ready else "not_ready",
            checks=list(checks),
            checked_at=utc_now(),
        )

    async def _run_probe(self, name: str, probe: Probe, success_detail: str) -> DependencyCheck:
        started = time.perf_counter()
        try:
            await asyncio.wait_for(probe(), timeout=self._timeout_seconds)
        except Exception:
            logger.warning(
                "Dependency readiness probe failed",
                extra={"dependency": name, "timeout_seconds": self._timeout_seconds},
                exc_info=True,
            )
            return DependencyCheck(
                name=name,
                status="down",
                latency_ms=round((time.perf_counter() - started) * 1000, 2),
                detail=f"{name} did not respond successfully. See server logs for the cause.",
            )
        return DependencyCheck(
            name=name,
            status="up",
            latency_ms=round((time.perf_counter() - started) * 1000, 2),
            detail=success_detail,
        )

    async def _probe_postgresql(self) -> None:
        async with self._engine.connect() as connection:
            result = await connection.execute(text("SELECT 1"))
            if result.scalar_one() != 1:
                raise RuntimeError("PostgreSQL did not return the expected readiness result")

    async def _probe_redis(self) -> None:
        client = Redis.from_url(
            self._redis_url,
            socket_connect_timeout=self._timeout_seconds,
            socket_timeout=self._timeout_seconds,
        )
        try:
            pong = await client.ping()
            if pong is not True:
                raise RuntimeError("Redis did not acknowledge PING")
        finally:
            await client.aclose()

    async def _probe_opa(self) -> None:
        async with httpx.AsyncClient(timeout=self._timeout_seconds) as client:
            response = await client.get(f"{self._opa_url}/health")
            response.raise_for_status()
