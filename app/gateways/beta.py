"""
Gateway Beta — simulated payment gateway.
Profile: moderate latency, moderate success rate (mid-tier gateway).
"""
from app.gateways.base import BaseGateway, GatewayResult


class GatewayBeta(BaseGateway):
    name = "Beta"
    min_latency = 0.15
    max_latency = 0.5
    success_probability = 0.88
    timeout_probability = 0.03

    async def process_payment(self, amount: float) -> GatewayResult:
        return await self._run(amount)
