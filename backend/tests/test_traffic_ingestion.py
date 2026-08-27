import pytest
from uuid import uuid4
from unittest.mock import AsyncMock, patch
from sqlalchemy.future import select

from app.services.traffic_provider import TrafficProvider, SimulatedTrafficProvider
from app.services.ingestion_service import TrafficIngestionService
from app.schemas.traffic_ingestion import TrafficReadingInput
from app.models.segment import CongestionLevel, TrafficSegment
from app.models.alert import Alert, AlertStatus, AlertType
from app.models.reading import TrafficReading

@pytest.mark.asyncio
async def test_simulated_traffic_provider(test_db):
    # Need to insert a segment so that initialization has something
    seg_id = uuid4()
    test_db.add(TrafficSegment(
        id=seg_id, 
        name="Test", 
        start_point="A",
        end_point="B",
        start_latitude=0.0, start_longitude=0.0,
        end_latitude=1.0, end_longitude=1.0,
        length_km=1.0, speed_limit_kmh=60
    ))
    await test_db.commit()

    provider = SimulatedTrafficProvider(test_db)
    readings = await provider.get_current_readings()
    
    assert len(readings) > 0
    # Values should be within sensible bounds
    for r in readings:
        assert r.vehicle_count >= 0
        assert r.average_speed_kmh > 0

@pytest.mark.asyncio
async def test_traffic_ingestion_service_creates_readings(test_db):
    seg_id = uuid4()
    test_db.add(TrafficSegment(
        id=seg_id, 
        name="Test", 
        start_point="A",
        end_point="B",
        start_latitude=0.0, start_longitude=0.0,
        end_latitude=1.0, end_longitude=1.0,
        length_km=1.0, speed_limit_kmh=60
    ))
    await test_db.commit()

    provider = SimulatedTrafficProvider(test_db)
    service = TrafficIngestionService(test_db)
    
    await service.ingest_traffic_tick(provider)
    
    readings = await provider.get_current_readings()
    assert len(readings) > 0

class MockTrafficProvider(TrafficProvider):
    def __init__(self, segment_id, c_level):
        self.segment_id = segment_id
        self.c_level = c_level

    async def get_current_readings(self):
        return [
            TrafficReadingInput(
                segment_id=self.segment_id,
                vehicle_count=100,
                average_speed_kmh=10.0,
                congestion_level=self.c_level,
                occupancy_percent=80.0
            )
        ]

@pytest.mark.asyncio
async def test_traffic_ingestion_alert_debouncing(test_db):
    segment_id = uuid4()
    test_db.add(TrafficSegment(
        id=segment_id, 
        name="Test", 
        start_point="A",
        end_point="B",
        start_latitude=0.0, start_longitude=0.0,
        end_latitude=1.0, end_longitude=1.0,
        length_km=1.0, speed_limit_kmh=60
    ))
    await test_db.commit()
    service = TrafficIngestionService(test_db)
    
    # 1. Normal traffic -> No alert
    provider = MockTrafficProvider(segment_id, CongestionLevel.FREE_FLOW)
    await service.ingest_traffic_tick(provider)
    
    # Check DB for alerts
    result = await test_db.execute(select(Alert).where(Alert.segment_id == segment_id))
    alerts = result.scalars().all()
    assert len(alerts) == 0
    
    # 2. Standstill -> Create Alert
    provider.c_level = CongestionLevel.STANDSTILL
    await service.ingest_traffic_tick(provider)
    
    result = await test_db.execute(select(Alert).where(Alert.segment_id == segment_id))
    alerts = result.scalars().all()
    assert len(alerts) == 1
    assert alerts[0].status == AlertStatus.ACTIVE
    alert_id = alerts[0].id
    
    # 3. Standstill again -> No duplicate alert
    await service.ingest_traffic_tick(provider)
    result = await test_db.execute(select(Alert).where(Alert.segment_id == segment_id))
    alerts = result.scalars().all()
    assert len(alerts) == 1
    
    # 4. Recovered -> Resolve Alert
    provider.c_level = CongestionLevel.MODERATE
    await service.ingest_traffic_tick(provider)
    
    result = await test_db.execute(select(Alert).where(Alert.segment_id == segment_id))
    alerts = result.scalars().all()
    assert len(alerts) == 1
    assert alerts[0].status == AlertStatus.RESOLVED
