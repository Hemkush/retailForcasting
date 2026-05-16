"""Circuit breaker that halts autonomous retraining after repeated failures.

Each retraining cycle that fails to produce a promotable challenger
increments consecutive_failures.  When the count reaches FAILURE_THRESHOLD
the breaker opens and all decisions are routed to the human review queue
until a PLANNER manually resets it via the API.
"""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from core.exceptions import CircuitBreakerOpenException
from core.logging import get_logger

logger = get_logger(__name__)

FAILURE_THRESHOLD = 3


class CircuitBreaker:
    """Persistent circuit-breaker state stored in circuit_breaker_state table."""

    # ── Internal helpers ──────────────────────────────────────────────────────

    async def _current(self, db: AsyncSession) -> dict:
        result = await db.execute(
            text("""
                SELECT consecutive_failures, is_open
                FROM circuit_breaker_state
                ORDER BY updated_at DESC
                LIMIT 1
            """)
        )
        row = result.fetchone()
        if row is None:
            return {"consecutive_failures": 0, "is_open": False}
        return {"consecutive_failures": int(row[0]), "is_open": bool(row[1])}

    async def _upsert(
        self,
        db: AsyncSession,
        failures: int,
        is_open: bool,
        reason: str = "",
    ) -> None:
        await db.execute(
            text("""
                INSERT INTO circuit_breaker_state
                    (id, updated_at, consecutive_failures, is_open, last_failure_reason)
                VALUES
                    (gen_random_uuid(), NOW(), :failures, :is_open, :reason)
            """),
            {"failures": failures, "is_open": is_open, "reason": reason},
        )
        await db.commit()

    # ── Public API ────────────────────────────────────────────────────────────

    async def is_open(self, db: AsyncSession) -> bool:
        """Return True if the circuit breaker is currently open."""
        state = await self._current(db)
        return state["is_open"]

    async def check_or_raise(self, db: AsyncSession) -> None:
        """Raise CircuitBreakerOpenException if the breaker is open."""
        if await self.is_open(db):
            logger.info("Circuit breaker is open — blocking autonomous action")
            raise CircuitBreakerOpenException()

    async def record_failure(self, db: AsyncSession, reason: str) -> None:
        """Increment consecutive_failures; open breaker if threshold reached."""
        state = await self._current(db)
        new_failures = state["consecutive_failures"] + 1
        now_open = new_failures >= FAILURE_THRESHOLD
        await self._upsert(db, new_failures, now_open, reason)
        if now_open:
            logger.warning(
                "Circuit breaker OPENED after %d consecutive failures", new_failures
            )
        else:
            logger.info(
                "Failure recorded: %d / %d threshold", new_failures, FAILURE_THRESHOLD
            )

    async def record_success(self, db: AsyncSession) -> None:
        """Reset consecutive_failures to 0 on a successful promotion."""
        await self._upsert(db, failures=0, is_open=False, reason="")
        logger.info("Circuit breaker: consecutive_failures reset to 0")

    async def reset(self, db: AsyncSession) -> None:
        """Manual PLANNER reset: open=False, failures=0."""
        await self._upsert(db, failures=0, is_open=False, reason="manual_reset")
        logger.info("Circuit breaker manually reset by PLANNER")

    async def get_state(self, db: AsyncSession) -> dict:
        """Return current breaker state dict for API responses."""
        return await self._current(db)


circuit_breaker = CircuitBreaker()
