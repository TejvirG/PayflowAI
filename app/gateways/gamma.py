"""
Gateway Gamma — simulated payment gateway.
Profile: higher latency, lower (budget) success rate but cheapest to operate.
"""
from app.gateways.base import BaseGateway, GatewayResult


class GatewayGamma(BaseGateway):
    name = "Gamma"
    min_latency = 0.3
    max_latency = 0.8
    success_probability = 0.80
    timeout_probability = 0.05

    async def process_payment(self, amount: float) -> GatewayResult:
        return await self._run(amount)
