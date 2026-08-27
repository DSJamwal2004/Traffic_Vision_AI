import { useMemo } from 'react';
import { useSegments, useRoute, useRouteTraffic } from '../../api/queries';
import { BaseMap } from '../../components/ui/Map/BaseMap';
import type { HeatmapItemRead, CongestionLevel } from '../../api/models';

interface RouteMapProps {
  selectedRouteId: string | null;
  compareIds: string[]; // If we want to support multi-route rendering later
}

export function RouteMap({ selectedRouteId }: RouteMapProps) {
  const { data: allSegments } = useSegments();
  const { data: route } = useRoute(selectedRouteId);
  const { data: traffic } = useRouteTraffic(selectedRouteId);

  const heatmapData = useMemo(() => {
    if (!allSegments) return [];
    
    // If no route is selected, we could either show nothing or all segments. 
    // For Route Intelligence, it makes sense to show only the selected route's segments.
    if (!route || !selectedRouteId) return [];

    // Create a map of traffic data by segment id
    const trafficMap = new Map();
    if (traffic) {
      traffic.segment_traffic.forEach(st => {
        trafficMap.set(st.segment_id, st);
      });
    }

    const items: HeatmapItemRead[] = [];
    
    // Ensure we process them in the correct sequence order!
    // Sort route_segments by sequence_order
    const sortedRouteSegments = [...route.route_segments].sort((a, b) => a.sequence_order - b.sequence_order);

    sortedRouteSegments.forEach(rs => {
      const segmentDef = allSegments.find(s => s.id === rs.segment_id);
      if (!segmentDef) return;

      const st = trafficMap.get(rs.segment_id);

      items.push({
        segment_id: rs.segment_id,
        congestion_level: st?.congestion_level || ('UNKNOWN' as CongestionLevel), // BaseMap will default to gray if unknown
        vehicle_count: st?.vehicle_count || 0,
        average_speed_kmh: st?.average_speed_kmh || segmentDef.speed_limit_kmh,
        recorded_at: st?.recorded_at || new Date().toISOString(),
        start_latitude: segmentDef.start_latitude,
        start_longitude: segmentDef.start_longitude,
        end_latitude: segmentDef.end_latitude,
        end_longitude: segmentDef.end_longitude
      });
    });

    return items;
  }, [allSegments, route, selectedRouteId, traffic]);

  return (
    <div className="w-full h-full bg-slate-950">
      <BaseMap
        heatmapData={heatmapData}
        selectedSegmentId={null}
        onSegmentSelect={() => {}}
      />
    </div>
  );
}
