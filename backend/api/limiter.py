"""Shared slowapi rate limiter instance — imported by routes that need per-endpoint limits."""

from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address, default_limits=["200/day", "60/minute"])
