"""
Gateway registry — maps gateway name to its implementation class.
"""
from app.gateways.alpha import GatewayAlpha
from app.gateways.base import BaseGateway, GatewayResult
from app.gateways.beta import GatewayBeta
from app.gateways.gamma import GatewayGamma

GATEWAY_REGISTRY: dict[str, BaseGateway] = {
    "Alpha": GatewayAlpha(),
    "Beta": GatewayBeta(),
    "Gamma": GatewayGamma(),
}

__all__ = ["BaseGateway", "GatewayResult", "GATEWAY_REGISTRY", "GatewayAlpha", "GatewayBeta", "GatewayGamma"]
