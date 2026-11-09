from __future__ import annotations

import asyncio
import logging
import signal
from contextlib import suppress
from typing import NoReturn

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import RecoverySettings, get_recovery_settings
from app.services.execution_recovery import ExecutionRecoveryService

logger = logging.getLogger(__name__)


async def _periodic_recovery(
    service: ExecutionRecoveryService,
    interval_seconds: int,
) -> None:
    while True:
        await asyncio.sleep(interval_seconds)
        try:
            await service.recover_once()
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Execution recovery pass failed")


async def _run(settings: RecoverySettings) -> int:
    logging.basicConfig(level=logging.INFO)
    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    session_factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    try:
        async with session_factory() as session:
            current_user = (await session.execute(text("SELECT current_user"))).scalar_one()
            await session.rollback()
        if current_user != settings.db_user:
            raise RuntimeError("Recovery worker connected with an unexpected database identity")

        service = ExecutionRecoveryService(session_factory)
        # Startup must fail closed if the worker role cannot execute recovery.
        await service.recover_once()

        stop = asyncio.Event()
        loop = asyncio.get_running_loop()

        def request_stop() -> None:
            loop.call_soon_threadsafe(stop.set)

        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                loop.add_signal_handler(sig, request_stop)
            except (NotImplementedError, RuntimeError):
                signal.signal(sig, lambda *_: request_stop())

        periodic = asyncio.create_task(
            _periodic_recovery(service, settings.interval_seconds),
            name="execution-recovery-periodic",
        )
        try:
            await stop.wait()
        finally:
            periodic.cancel()
            with suppress(asyncio.CancelledError):
                await periodic

        logger.info("Execution recovery worker stopped")
        return 0
    finally:
        await engine.dispose()


def main() -> int:
    try:
        settings = get_recovery_settings()
    except Exception:
        logger.exception("Recovery worker configuration is missing or invalid")
        return 2
    try:
        return asyncio.run(_run(settings))
    except KeyboardInterrupt:
        return 0
    except Exception:
        logger.exception("Recovery worker failed")
        return 3


def entrypoint() -> NoReturn:
    raise SystemExit(main())


if __name__ == "__main__":
    entrypoint()
