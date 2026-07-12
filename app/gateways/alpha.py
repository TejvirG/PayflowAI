"""
Gateway Alpha — simulated payment gateway.
Profile: low latency, high success rate (premium gateway).
"""
from app.gateways.base import BaseGateway, GatewayResult


class GatewayAlpha(BaseGateway):
    name = "Alpha"
    min_latency = 0.05
    max_latency = 0.25
    success_probability = 0.95
    timeout_probability = 0.01

    async def process_payment(self, amount: float) -> GatewayResult:
        return await self._run(amount)
