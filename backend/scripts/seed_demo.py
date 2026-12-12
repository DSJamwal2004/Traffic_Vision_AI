import asyncio
import uuid
import random
from datetime import datetime, timedelta, UTC

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.models.camera import TrafficCamera, CameraStatus
from app.models.segment import TrafficSegment, SegmentStatus, CongestionLevel
from app.models.route import Route, RouteSegment
from app.models.reading import TrafficReading
from app.models.prediction import TrafficPrediction
from app.models.alert import Alert, AlertType, AlertSeverity, AlertStatus
from app.models.user import UserRole

from app.repositories.prediction_repository import PredictionRepository
from app.repositories.segment_repository import SegmentRepository
from app.repositories.reading_repository import ReadingRepository
from app.repositories.notification_repository import NotificationRepository
from app.repositories.user_repository import UserRepository
from app.services.notification_provider import LogNotificationProvider
from app.services.notification_service import NotificationService
from app.services.prediction_service import PredictionService
from app.core.exceptions import InsufficientReadingsError
from app.ml.feature_engineering import classify_congestion
from app.ml.prediction_engine import InsufficientTrainingDataError

# Deterministic namespace for demo data
DEMO_NAMESPACE = uuid.UUID('d3f7f892-12a2-4752-9c98-1e43e33e9b1d')

def make_uuid(name: str) -> uuid.UUID:
    return uuid.uuid5(DEMO_NAMESPACE, name)

# Pune Nodes
NODES = {
    'ph3': (18.5835, 73.7188),
    'mega': (18.5838, 73.7259),
    'tcs': (18.5878, 73.7317),
    'wipro': (18.5913, 73.7389),
    'shivaji': (18.5947, 73.7431),
    'bhumkar': (18.6015, 73.7538),
    # On NH48, located with TomTom Search (2026-12-05). Real order along the
    # highway is Bhumkar -> Sayaji -> Wakad Bridge -> Balewadi.
    'wakad': (18.5920, 73.7583),
    'sayaji': (18.5995, 73.7549),
    'balewadi': (18.5772, 73.7645),
    'baner_orchid': (18.5684, 73.7709),
    'baner_dmart': (18.5621, 73.7766),
    'baner_pancard': (18.5574, 73.7842),
    'baner_maha': (18.5524, 73.7937),
    'university': (18.5363, 73.8291),
    'jagtap': (18.5913, 73.7915),
    'parihar': (18.5619, 73.8058),
    'bremen': (18.5562, 73.8115),
    'ph2': (18.5973, 73.7259),
}

# Display names for the nodes above (segment start/end points shown in the UI).
NODE_LABELS = {
    'ph3': 'Hinjewadi Phase 3',
    'mega': 'Megapolis',
    'tcs': 'TCS Circle',
    'wipro': 'Wipro Circle',
    'shivaji': 'Shivaji Chowk',
    'bhumkar': 'Bhumkar Chowk',
    'wakad': 'Wakad Bridge',
    'sayaji': 'Sayaji Hotel',
    'balewadi': 'Balewadi',
    'baner_orchid': 'Baner Orchid',
    'baner_dmart': 'Baner Dmart',
    'baner_pancard': 'Pancard Club',
    'baner_maha': 'Mahabaleshwar Hotel',
    'university': 'Pune University',
    'jagtap': 'Jagtap Dairy',
    'parihar': 'Parihar Chowk',
    'bremen': 'Bremen Chowk',
    'ph2': 'Hinjewadi Phase 2',
}

# Distances in km (approximate based on straight line * 1.3 for roads)
import math
def haversine(lat1, lon1, lat2, lon2):
    R = 6371.0
    lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c * 1.3

SEGMENTS = [
    ('s1', 'Hinjewadi Ph3 to Megapolis', 'ph3', 'mega', 60, 'arterial_in'),
    ('s2', 'Megapolis to TCS Circle', 'mega', 'tcs', 60, 'arterial_in'),
    ('s3', 'TCS Circle to Wipro', 'tcs', 'wipro', 60, 'arterial_in'),
    ('s4', 'Wipro to Shivaji Chowk', 'wipro', 'shivaji', 50, 'arterial_in'),
    ('s5', 'Shivaji to Bhumkar Chowk', 'shivaji', 'bhumkar', 50, 'arterial_in'),
    ('s6', 'Bhumkar to Sayaji', 'bhumkar', 'sayaji', 60, 'arterial_in'),
    ('s7', 'Sayaji to Wakad Bridge', 'sayaji', 'wakad', 80, 'arterial_in'),
    ('s8', 'Wakad Bridge to Balewadi', 'wakad', 'balewadi', 80, 'arterial_in'),
    ('s9', 'Balewadi to Baner Orchid', 'balewadi', 'baner_orchid', 50, 'arterial_out'),
    ('s10', 'Baner Orchid to Dmart', 'baner_orchid', 'baner_dmart', 50, 'arterial_out'),
    ('s11', 'Baner Dmart to Pancard', 'baner_dmart', 'baner_pancard', 50, 'arterial_out'),
    ('s12', 'Baner Pancard to Mahabaleshwar', 'baner_pancard', 'baner_maha', 50, 'arterial_out'),
    ('s13', 'Baner Mahabaleshwar to University', 'baner_maha', 'university', 60, 'arterial_out'),
    ('s14', 'Wakad Bridge to Jagtap Dairy', 'wakad', 'jagtap', 60, 'secondary'),
    ('s15', 'Jagtap Dairy to Parihar Chowk', 'jagtap', 'parihar', 50, 'secondary'),
    ('s16', 'Parihar Chowk to Bremen', 'parihar', 'bremen', 50, 'secondary'),
    ('s17', 'Bremen to University', 'bremen', 'university', 50, 'secondary'),
    ('s18', 'Balewadi to Parihar Chowk', 'balewadi', 'parihar', 40, 'minor'),
    ('s19', 'Wipro to Phase 2', 'wipro', 'ph2', 50, 'secondary'),
    ('s20', 'Phase 2 to Bhumkar', 'ph2', 'bhumkar', 50, 'secondary'),
]

CAMERAS = [
    ('c1', 'TCS Traffic Cam', 'tcs', 'TCS Circle, Hinjewadi'),
    ('c2', 'Wipro Signal Cam', 'wipro', 'Wipro Circle Phase 1'),
    ('c3', 'Shivaji Chowk PTZ', 'shivaji', 'Shivaji Chowk'),
    ('c4', 'Bhumkar Traffic Sensor', 'bhumkar', 'Bhumkar Chowk Bridge'),
    ('c5', 'Wakad Underpass', 'wakad', 'Wakad Bridge Entry'),
    ('c6', 'Balewadi Stadium', 'balewadi', 'Balewadi Stadium Road'),
    ('c7', 'Baner Dmart', 'baner_dmart', 'Baner Dmart Signal'),
    ('c8', 'University Circle PTZ', 'university', 'Pune University Main Circle'),
    ('c9', 'Jagtap Dairy BRTS', 'jagtap', 'Jagtap Dairy Signal'),
    ('c10', 'Parihar Chowk Aundh', 'parihar', 'Aundh Parihar Chowk'),
]

ROUTES = [
    ('r1', 'Hinjewadi to University (Baner Rd)', 'Hinjewadi Phase 3', 'Pune University', ['s1', 's2', 's3', 's4', 's5', 's6', 's7', 's8', 's9', 's10', 's11', 's12', 's13']),
    ('r2', 'Hinjewadi to University (Aundh)', 'Hinjewadi Phase 3', 'Pune University', ['s1', 's2', 's3', 's4', 's5', 's6', 's7', 's14', 's15', 's16', 's17']),
    ('r3', 'Hinjewadi to Aundh (Balewadi)', 'Hinjewadi Phase 3', 'Aundh', ['s1', 's2', 's3', 's4', 's5', 's6', 's7', 's8', 's18']),
    ('r4', 'Wipro to Wakad (Phase 2)', 'Wipro Circle', 'Wakad Bridge', ['s19', 's20', 's6', 's7']),
    ('r5', 'Wakad to University (Baner Rd)', 'Wakad Bridge', 'Pune University', ['s8', 's9', 's10', 's11', 's12', 's13']),
    ('r6', 'Wakad to University (Aundh)', 'Wakad Bridge', 'Pune University', ['s14', 's15', 's16', 's17']),
]

def generate_curve(hour, profile, weekday):
    # Base volume factor 0 to 1
    if profile == 'arterial_in': # High in morning, med evening
        if 8 <= hour <= 11: v = 0.9
        elif 17 <= hour <= 20: v = 0.6
        elif 0 <= hour <= 5: v = 0.1
        else: v = 0.4
    elif profile == 'arterial_out': # Med morning, high evening
        if 8 <= hour <= 11: v = 0.5
        elif 17 <= hour <= 20: v = 0.95
        elif 0 <= hour <= 5: v = 0.1
        else: v = 0.4
    elif profile == 'secondary':
        if 8 <= hour <= 11: v = 0.7
        elif 17 <= hour <= 20: v = 0.7
        elif 0 <= hour <= 5: v = 0.1
        else: v = 0.3
    else: # minor
        if 8 <= hour <= 11: v = 0.4
        elif 17 <= hour <= 20: v = 0.4
        elif 0 <= hour <= 5: v = 0.05
        else: v = 0.2
        
    if not weekday:
        v = v * 0.5 + 0.1 # Weekend is flatter and lower
        
    return v

def determine_congestion(avg_speed_kmh, speed_limit_kmh):
    """Same taxonomy as live readings and forecasts: speed / posted limit (AUDIT-007)."""
    return CongestionLevel(classify_congestion(avg_speed_kmh, speed_limit_kmh))


async def clean_database(conn):
    print("Cleaning existing DEMO data...")
    # Delete based on our UUIDs
    seg_ids = tuple([make_uuid(s[0]) for s in SEGMENTS])
    cam_ids = tuple([make_uuid(c[0]) for c in CAMERAS])
    route_ids = tuple([make_uuid(r[0]) for r in ROUTES])
    
    # We'll use SQLAlchemy IN clause
    if not seg_ids: return
    
    # Bottom-up deletion
    await conn.execute(text("DELETE FROM notifications WHERE alert_id IN (SELECT id FROM alerts WHERE segment_id = ANY(:sids))"), {"sids": list(seg_ids)})
    await conn.execute(text("DELETE FROM route_segments WHERE route_id = ANY(:rids) OR segment_id = ANY(:sids)"), {"rids": list(route_ids), "sids": list(seg_ids)})
    await conn.execute(text("DELETE FROM routes WHERE id = ANY(:rids)"), {"rids": list(route_ids)})
    await conn.execute(text("DELETE FROM traffic_readings WHERE segment_id = ANY(:sids)"), {"sids": list(seg_ids)})
    await conn.execute(text("DELETE FROM traffic_predictions WHERE segment_id = ANY(:sids)"), {"sids": list(seg_ids)})
    await conn.execute(text("DELETE FROM alerts WHERE segment_id = ANY(:sids)"), {"sids": list(seg_ids)})
    
    # Remove camera bindings first, then delete segments
    await conn.execute(text("UPDATE traffic_segments SET camera_id = NULL WHERE camera_id = ANY(:cids)"), {"cids": list(cam_ids)})
    await conn.execute(text("DELETE FROM traffic_segments WHERE id = ANY(:sids)"), {"sids": list(seg_ids)})
    await conn.execute(text("DELETE FROM traffic_cameras WHERE id = ANY(:cids)"), {"cids": list(cam_ids)})

async def seed_predictions_and_alerts(SessionLocal) -> dict:
    """
    Generate demo predictions, alerts and notifications.

    Each stage commits in its own transaction so that an optional stage can
    never roll back data produced by an earlier one (AUDIT-003):
      1. predictions  2. alerts  3. notifications (recipients = existing active
      ADMIN / TRAFFIC_CONTROLLER users; skipped gracefully when there are none).
    """
    summary = {"predictions": 0, "alerts": 0, "notifications": 0, "notification_note": ""}

    # Stage 1: predictions for 15, 30 and 60 minute horizons
    async with SessionLocal() as session:
        pred_repo = PredictionRepository(session)
        seg_repo = SegmentRepository(session)
        read_repo = ReadingRepository(session)
        pred_svc = PredictionService(pred_repo, seg_repo, read_repo)

        for seg in SEGMENTS:
            seg_id = make_uuid(seg[0])
            for horizon in [15, 30, 60]:
                try:
                    await pred_svc.run_forecast(seg_id, horizon)
                    summary["predictions"] += 1
                except (InsufficientTrainingDataError, InsufficientReadingsError):
                    print(f"Insufficient data for {seg[0]}")
                except Exception as e:
                    print(f"Forecast error for {seg[0]}: {e}")
        await session.commit()

    # Stage 2: alerts for segments currently in HEAVY or STANDSTILL
    alert_ids: list[uuid.UUID] = []
    async with SessionLocal() as session:
        read_repo = ReadingRepository(session)
        for seg in SEGMENTS:
            seg_id = make_uuid(seg[0])
            latest_reading = await read_repo.get_latest_for_segment(seg_id)
            if latest_reading and latest_reading.congestion_level in [CongestionLevel.HEAVY, CongestionLevel.STANDSTILL]:
                alert = Alert(
                    id=uuid.uuid4(),
                    segment_id=seg_id,
                    title=f"Severe Congestion on {seg[1]}",
                    description="Traffic is operating significantly below expected speeds. Expect delays.",
                    severity=AlertSeverity.CRITICAL if latest_reading.congestion_level == CongestionLevel.STANDSTILL else AlertSeverity.HIGH,
                    status=AlertStatus.ACTIVE,
                    alert_type=AlertType.CONGESTION
                )
                session.add(alert)
                alert_ids.append(alert.id)
        await session.commit()
    summary["alerts"] = len(alert_ids)

    # Stage 3: notifications through NotificationService (optional)
    if not alert_ids:
        return summary
    try:
        async with SessionLocal() as session:
            user_repo = UserRepository(session)
            recipients = await user_repo.get_by_roles([UserRole.ADMIN, UserRole.TRAFFIC_CONTROLLER])
            if not recipients:
                summary["notification_note"] = (
                    "No active ADMIN or TRAFFIC_CONTROLLER users exist; skipped notifications. "
                    "Create an administrator with scripts/create_admin.py and re-run the seed "
                    "to populate notifications."
                )
                return summary
            notification_svc = NotificationService(
                NotificationRepository(session), user_repo, LogNotificationProvider()
            )
            for alert_id in alert_ids:
                alert = await session.get(Alert, alert_id)
                created = await notification_svc.generate_notifications_for_alert(alert)
                summary["notifications"] += len(created)
            await session.commit()
    except Exception as e:
        summary["notifications"] = 0
        summary["notification_note"] = (
            f"Notification generation failed ({type(e).__name__}); predictions and alerts were kept."
        )
    return summary


async def seed_demo():
    print("Starting DEMO seeding...")
    engine = create_async_engine(settings.database_url)
    SessionLocal = sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    
    async with engine.begin() as conn:
        await clean_database(conn)
        
    async with SessionLocal() as session:
        # 1. Cameras
        cameras = []
        for c_id_str, name, node, loc_name in CAMERAS:
            c = TrafficCamera(
                id=make_uuid(c_id_str),
                name=name,
                location_name=loc_name,
                latitude=NODES[node][0],
                longitude=NODES[node][1],
                status=CameraStatus.ACTIVE,
                description="SIMULATED DEMO INFRASTRUCTURE"
            )
            cameras.append(c)
        session.add_all(cameras)
        await session.commit()
        
        # 2. Segments
        segments = []
        for s_id_str, name, n1, n2, speed, profile in SEGMENTS:
            dist = haversine(NODES[n1][0], NODES[n1][1], NODES[n2][0], NODES[n2][1])
            
            # Find camera if this segment starts at a camera node
            cam_id = next((make_uuid(c[0]) for c in CAMERAS if c[2] == n1), None)
            
            s = TrafficSegment(
                id=make_uuid(s_id_str),
                name=name,
                start_point=NODE_LABELS[n1],
                end_point=NODE_LABELS[n2],
                start_latitude=NODES[n1][0],
                start_longitude=NODES[n1][1],
                end_latitude=NODES[n2][0],
                end_longitude=NODES[n2][1],
                length_km=round(dist, 2),
                speed_limit_kmh=speed,
                camera_id=cam_id,
                status=SegmentStatus.ACTIVE
            )
            segments.append(s)
        session.add_all(segments)
        await session.commit()
        
        # 3. Routes & RouteSegments
        for r_id_str, name, origin, dest, seg_strs in ROUTES:
            total_dist = 0.0
            for seg_str in seg_strs:
                seg = next(s for s in segments if s.id == make_uuid(seg_str))
                total_dist += seg.length_km

            r = Route(
                id=make_uuid(r_id_str),
                name=name,
                origin_name=origin,
                destination_name=dest,
                total_distance_km=round(total_dist, 2)
            )
            session.add(r)
            await session.flush()
            
            for i, seg_str in enumerate(seg_strs):
                seg = next(s for s in segments if s.id == make_uuid(seg_str))
                rs = RouteSegment(
                    route_id=r.id,
                    segment_id=seg.id,
                    sequence_order=i+1
                )
                session.add(rs)
            
        await session.commit()
        
        # 4. Readings
        print("Generating historical readings (7 days)...")
        now = datetime.now(UTC)
        start_time = now - timedelta(days=7)
        
        # We'll build up massive insert arrays
        readings = []
        
        # Seed random for deterministic output
        random.seed(42)
        
        for seg, _, _, _, speed, profile in SEGMENTS:
            seg_id = make_uuid(seg)
            capacity = speed * 15 # Arbitrary capacity baseline
            
            current = start_time
            while current <= now:
                # Diurnal profiles follow the corridor's local clock (IST), not UTC (AUDIT-006).
                local = current + timedelta(minutes=settings.traffic_local_utc_offset_minutes)
                weekday = local.weekday() < 5
                base_v = generate_curve(local.hour, profile, weekday)
                
                # Add noise
                noise = random.uniform(-0.1, 0.15)
                v = max(0.01, base_v + noise)
                
                # Introduce deterministic severe congestion at specific times
                if weekday and local.hour == 18 and local.minute < 30 and profile == 'arterial_out' and local.day % 2 == 0:
                    v = 1.15 # Standstill traffic event
                    
                v_count = int(v * capacity)
                
                # Speed inversely correlates with volume
                avg_speed = max(5.0, speed * (1.0 - (v * 0.7)))
                
                c_level = determine_congestion(avg_speed, speed)
                
                readings.append(
                    TrafficReading(
                        segment_id=seg_id,
                        recorded_at=current,
                        vehicle_count=v_count,
                        average_speed_kmh=avg_speed,
                        congestion_level=c_level,
                        # Same density -> occupancy mapping as the live simulator
                        # (traffic_provider.py); forecasts use occupancy lags.
                        occupancy_percent=min(100.0, round(v * 100, 2)),
                    )
                )
                current += timedelta(minutes=5)

        print(f"Inserting {len(readings)} readings...")
        # Chunk insert
        chunk_size = 10000
        for i in range(0, len(readings), chunk_size):
            session.add_all(readings[i:i+chunk_size])
            await session.commit()
            print(f"Inserted chunk {i//chunk_size + 1}")
            
    # 5. Predictions, alerts and (optional) notifications using actual services
    summary = await seed_predictions_and_alerts(SessionLocal)
    print(
        f"Predictions: {summary['predictions']} | Alerts: {summary['alerts']} | "
        f"Notifications: {summary['notifications']}"
    )
    if summary["notification_note"]:
        print(summary["notification_note"])

    print("Demo Seeding Complete!")
    await engine.dispose()

if __name__ == "__main__":
    asyncio.run(seed_demo())
