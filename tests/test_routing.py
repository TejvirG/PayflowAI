"""
Tests for the smart routing engine.
"""
from app.models.gateway import GatewayStats
from app.services.routing_service import (
    calculate_routing_score,
    ensure_gateway_stats_seeded,
    select_best_gateway,
    update_gateway_stats,
)


def test_gateway_stats_seeded_on_first_call(db_session):
    ensure_gateway_stats_seeded(db_session)
    stats = db_session.query(GatewayStats).all()
    names = {s.gateway_name for s in stats}
    assert names == {"Alpha", "Beta", "Gamma"}
    for s in stats:
        assert s.success_rate == 1.0
        assert s.average_latency == 0.0


def test_routing_score_formula():
    # score = 0.7 * success_rate - 0.3 * normalized_latency
    score = calculate_routing_score(success_rate=0.9, average_latency=0.2)
    expected = round((0.7 * 0.9) - (0.3 * 0.2), 6)
    assert round(score, 6) == expected


def test_higher_success_rate_wins_when_latency_equal():
    high = calculate_routing_score(success_rate=0.95, average_latency=0.3)
    low = calculate_routing_score(success_rate=0.80, average_latency=0.3)
    assert high > low


def test_lower_latency_wins_when_success_rate_equal():
    fast = calculate_routing_score(success_rate=0.9, average_latency=0.1)
    slow = calculate_routing_score(success_rate=0.9, average_latency=0.8)
    assert fast > slow


def test_select_best_gateway_picks_highest_score(db_session):
    ensure_gateway_stats_seeded(db_session)

    # Manually tilt stats so "Alpha" is clearly the best performer
    for gateway_name, success_rate, latency in [
        ("Alpha", 0.99, 0.05),
        ("Beta", 0.5, 0.5),
        ("Gamma", 0.3, 0.9),
    ]:
        stats = db_session.query(GatewayStats).filter(GatewayStats.gateway_name == gateway_name).first()
        stats.success_rate = success_rate
        stats.average_latency = latency
        db_session.add(stats)
    db_session.commit()

    best = select_best_gateway(db_session)
    assert best.gateway_name == "Alpha"


def test_update_gateway_stats_recomputes_rolling_average(db_session):
    ensure_gateway_stats_seeded(db_session)

    update_gateway_stats(db_session, "Beta", success=True, latency=0.2)
    stats = db_session.query(GatewayStats).filter(GatewayStats.gateway_name == "Beta").first()
    assert stats.total_requests == 1
    assert stats.successful_requests == 1
    assert round(stats.average_latency, 4) == 0.2
    assert stats.success_rate == 1.0

    update_gateway_stats(db_session, "Beta", success=False, latency=0.4)
    stats = db_session.query(GatewayStats).filter(GatewayStats.gateway_name == "Beta").first()
    assert stats.total_requests == 2
    assert stats.failed_requests == 1
    assert round(stats.average_latency, 4) == 0.3  # (0.2 + 0.4) / 2
    assert stats.success_rate == 0.5
