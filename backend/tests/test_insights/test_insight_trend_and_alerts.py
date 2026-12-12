"""
tests/test_insights/test_insight_trend_and_alerts.py

AUDIT-012: the insight engine must (a) report the trend of the current UTC
hour, or the most recent hour with data, instead of hourly_trends[-1] (always
23:00 UTC), and (b) only treat ACTIVE alerts as current incidents.
The alert checks run against a real database through AlertRepository.
"""
import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.alert import Alert, AlertSeverity, AlertStatus, AlertType
from app.models.reading import TrafficReading
from app.models.segment import CongestionLevel, TrafficSegment
from app.repositories.alert_repository import AlertRepository
from app.repositories.prediction_repository import PredictionRepository
from app.repositories.reading_repository import ReadingRepository
from app.repositories.route_repository import RouteRepository
from app.schemas.analytics import HourlyTrend, SegmentTrendsRead, TrendDirection
from app.schemas.insight import InsightType, RiskLevel
from app.services.insight_service import InsightService, select_latest_trend


def _trend(hour: int, current: float, direction: TrendDirection = TrendDirection.STABLE) -> HourlyTrend:
    return HourlyTrend(hour_of_day=hour, current_avg_vehicle_count=current, prior_avg_vehicle_count=10.0,
                       delta_percent=0.0, trend_direction=direction)


def _all_hours(**overrides: tuple[float, TrendDirection]) -> list[HourlyTrend]:
    """24 trends in AnalyticsService order (index 0 = 00:00 UTC), all empty unless overridden."""
    out = []
    for h in range(24):
        current, direction = overrides.get(f"h{h}", (0.0, TrendDirection.STABLE))
        out.append(_trend(h, current, direction))
    return out


# ── select_latest_trend (pure) ───────────────────────────────────────────────

def test_current_hour_is_selected_not_last_list_entry() -> None:
    trends = _all_hours(h9=(50.0, TrendDirection.INCREASING), h23=(80.0, TrendDirection.DECREASING))
    chosen = select_latest_trend(trends, reference_hour=9)
    assert (chosen.hour_of_day, chosen.trend_direction) == (9, TrendDirection.INCREASING)


def test_falls_back_to_most_recent_hour_with_data() -> None:
    trends = _all_hours(h7=(40.0, TrendDirection.DECREASING), h3=(10.0, TrendDirection.INCREASING))
    assert select_latest_trend(trends, reference_hour=9).hour_of_day == 7


def test_fallback_wraps_past_midnight() -> None:
    trends = _all_hours(h22=(40.0, TrendDirection.INCREASING), h5=(10.0, TrendDirection.STABLE))
    assert select_latest_trend(trends, reference_hour=1).hour_of_day == 22


def test_list_order_does_not_matter() -> None:
    trends = list(reversed(_all_hours(h14=(5.0, TrendDirection.INCREASING))))
    assert select_latest_trend(trends, reference_hour=14).hour_of_day == 14


@pytest.mark.parametrize("trends", [[], _all_hours()])
def test_no_hour_with_data_returns_none(trends) -> None:
    assert select_latest_trend(trends, reference_hour=12) is None


# ── InsightService against a real alert table ────────────────────────────────

async def _segment_with_reading(db: AsyncSession, level: CongestionLevel) -> uuid.UUID:
    seg = TrafficSegment(name="Insight seg", start_point="a", end_point="b", start_latitude=18.5,
                         start_longitude=73.7, end_latitude=18.6, end_longitude=73.8,
                         length_km=1.0, speed_limit_kmh=60)
    db.add(seg)
    await db.flush()
    db.add(TrafficReading(segment_id=seg.id, vehicle_count=100, average_speed_kmh=20.0,
                          congestion_level=level, recorded_at=datetime.now(UTC)))
    await db.commit()
    return seg.id


def _service(db: AsyncSession, trends: list[HourlyTrend]) -> InsightService:
    analytics = AsyncMock()
    analytics.get_segment_trends.return_value = SegmentTrendsRead(segment_id=uuid.uuid4(), hourly_trends=trends)
    return InsightService(
        reading_repo=ReadingRepository(db),
        prediction_repo=PredictionRepository(db),
        alert_repo=AlertRepository(db),
        route_repo=RouteRepository(db),
        analytics_service=analytics,       # date_trunc is PostgreSQL-only; trend math is tested above
        route_service=AsyncMock(),
    )


def _alert(seg: uuid.UUID, severity: AlertSeverity, status: AlertStatus, title: str,
           alert_type: AlertType = AlertType.ACCIDENT) -> Alert:
    return Alert(segment_id=seg, title=title, alert_type=alert_type, severity=severity, status=status)


async def test_resolved_critical_alert_is_not_reported_as_active(test_db: AsyncSession) -> None:
    seg = await _segment_with_reading(test_db, CongestionLevel.MODERATE)
    test_db.add_all([
        _alert(seg, AlertSeverity.CRITICAL, AlertStatus.RESOLVED, "Old pile-up"),
        _alert(seg, AlertSeverity.CRITICAL, AlertStatus.DISMISSED, "False alarm", AlertType.WEATHER),
    ])
    await test_db.commit()
    insight = await _service(test_db, []).generate_segment_insight(seg)
    assert insight.insight_type != InsightType.INCIDENT_RISK
    assert insight.risk_level != RiskLevel.CRITICAL
    assert not any("alert active" in e for e in insight.evidence)


async def test_active_critical_alert_wins_over_resolved_and_high(test_db: AsyncSession) -> None:
    seg = await _segment_with_reading(test_db, CongestionLevel.MODERATE)
    test_db.add_all([
        _alert(seg, AlertSeverity.CRITICAL, AlertStatus.RESOLVED, "Old pile-up"),
        _alert(seg, AlertSeverity.HIGH, AlertStatus.ACTIVE, "Stalled truck", AlertType.ROADWORKS),
        _alert(seg, AlertSeverity.CRITICAL, AlertStatus.ACTIVE, "Bridge closed", AlertType.ROAD_CLOSURE),
    ])
    await test_db.commit()
    insight = await _service(test_db, []).generate_segment_insight(seg)
    assert (insight.insight_type, insight.risk_level) == (InsightType.INCIDENT_RISK, RiskLevel.CRITICAL)
    assert "CRITICAL alert active: Bridge closed." in insight.evidence


async def test_only_active_high_alert_is_reported(test_db: AsyncSession) -> None:
    seg = await _segment_with_reading(test_db, CongestionLevel.MODERATE)
    test_db.add_all([
        _alert(seg, AlertSeverity.CRITICAL, AlertStatus.RESOLVED, "Old pile-up"),
        _alert(seg, AlertSeverity.HIGH, AlertStatus.ACTIVE, "Stalled truck", AlertType.ROADWORKS),
    ])
    await test_db.commit()
    insight = await _service(test_db, []).generate_segment_insight(seg)
    assert insight.risk_level != RiskLevel.CRITICAL
    assert "HIGH severity alert active: Stalled truck." in insight.evidence


async def test_evidence_names_the_hour_actually_used(test_db: AsyncSession) -> None:
    seg = await _segment_with_reading(test_db, CongestionLevel.HEAVY)
    hour = datetime.now(UTC).hour
    trends = _all_hours(**{f"h{hour}": (90.0, TrendDirection.INCREASING),
                           "h23" if hour != 23 else "h0": (5.0, TrendDirection.DECREASING)})
    insight = await _service(test_db, trends).generate_segment_insight(seg)
    assert any(f"current hour ({hour:02d}:00 UTC" in e and "INCREASING" in e for e in insight.evidence)
    # HEAVY + increasing current-hour trend -> worsening congestion warning (Rule 3)
    assert (insight.insight_type, insight.risk_level) == (InsightType.PREDICTIVE_WARNING, RiskLevel.HIGH)


async def test_missing_trend_data_produces_no_trend_evidence(test_db: AsyncSession) -> None:
    seg = await _segment_with_reading(test_db, CongestionLevel.HEAVY)
    insight = await _service(test_db, _all_hours()).generate_segment_insight(seg)
    assert not any("trend" in e.lower() for e in insight.evidence)
    assert insight.insight_type != InsightType.PREDICTIVE_WARNING or "Predicted" in insight.title
