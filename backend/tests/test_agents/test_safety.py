"""Unit tests for CircuitBreaker logic."""

import pytest
from unittest.mock import AsyncMock, MagicMock

from agents.safety import CircuitBreaker
from core.exceptions import CircuitBreakerOpenException


@pytest.mark.asyncio
async def test_circuit_breaker_closed_by_default() -> None:
    cb = CircuitBreaker()
    db = AsyncMock()
    # Stub is_open to return False (default closed state)
    cb.is_open = AsyncMock(return_value=False)
    await cb.check_or_raise(db)  # should not raise


@pytest.mark.asyncio
async def test_circuit_breaker_raises_when_open() -> None:
    cb = CircuitBreaker()
    db = AsyncMock()
    cb.is_open = AsyncMock(return_value=True)
    with pytest.raises(CircuitBreakerOpenException):
        await cb.check_or_raise(db)
