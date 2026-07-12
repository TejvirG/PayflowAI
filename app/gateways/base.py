"""
Abstract base class for simulated payment gateways.

Each concrete gateway simulates latency and success/failure behaviour so the
routing engine has realistic, differing statistics to route against.
"""
import asyncio
import random
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class GatewayResult:
    success: bool
    latency: float  # seconds
    transaction_id: str | None
    message: str


class BaseGateway(ABC):
    name: str = "base"
    # Latency range in seconds
    min_latency: float = 0.1
    max_latency: float = 0.5
    # Probability of success (0..1)
    success_probability: float = 0.9
    # Probability of a hard timeout (counts as failure, higher latency)
    timeout_probability: float = 0.02

    @abstractmethod
    async def process_payment(self, amount: float) -> GatewayResult:
        ...

    async def _simulate_latency(self) -> float:
        latency = random.uniform(self.min_latency, self.max_latency)
        await asyncio.sleep(min(latency, 0.05))  # capped sleep to keep tests/dev fast
        return latency

    def _simulate_outcome(self) -> tuple[bool, str]:
        roll = random.random()
        if roll < self.timeout_probability:
            return False, "Gateway timeout — no response received"
        if roll < self.timeout_probability + (1 - self.success_probability):
            return False, "Payment declined by gateway"
        return True, "Payment processed successfully"

    async def _run(self, amount: float) -> GatewayResult:
        latency = await self._simulate_latency()
        success, message = self._simulate_outcome()
        txn_id = f"{self.name.lower()}_{uuid.uuid4().hex[:16]}" if success else None
        return GatewayResult(success=success, latency=latency, transaction_id=txn_id, message=message)
