import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Badge } from '../../components/ui/Badge';
import type { HeatmapItemRead, SegmentRead } from '../../api/models';
import { Activity, Car, Clock, Navigation } from 'lucide-react';

interface CurrentTrafficPanelProps {
  segmentId: string | null;
  heatmapData: HeatmapItemRead[] | undefined;
  /** The segment was chosen by default (busiest right now), not by the user. */
  autoSelected?: boolean;
  segmentsData: SegmentRead[] | undefined;
}

export function CurrentTrafficPanel({ segmentId, heatmapData, segmentsData, autoSelected = false }: CurrentTrafficPanelProps) {
  if (!segmentId) {
    return (
      <Card className="h-full flex items-center justify-center text-slate-400 p-6 text-center">
        <div>
          <Navigation className="w-12 h-12 mx-auto mb-3 text-slate-600" />
          <p>Select a segment on the map to view current traffic details.</p>
        </div>
      </Card>
    );
  }

  const trafficData = heatmapData?.find(item => item.segment_id === segmentId);
  const segmentMeta = segmentsData?.find(item => item.id === segmentId);

  if (!trafficData) {
    return (
      <Card className="h-full p-4 text-slate-400">
        No traffic data available for the selected segment.
      </Card>
    );
  }

  const getBadgeVariant = (level: string) => {
    switch (level) {
      case 'FREE_FLOW':
      case 'LIGHT': return 'success';
      case 'MODERATE': return 'warning';
      case 'HEAVY': 
      case 'STANDSTILL': return 'error';
      default: return 'default';
    }
  };

  return (
    <Card className="h-full flex flex-col">
      <CardHeader>
        <CardTitle>Current Traffic</CardTitle>
        <Badge variant={getBadgeVariant(trafficData.congestion_level)}>
          {trafficData.congestion_level.replace('_', ' ')}
        </Badge>
      </CardHeader>
      <CardContent className="flex-1 flex flex-col justify-center space-y-6">
        <div>
          <p className="text-sm text-slate-400 mb-1">Segment</p>
          <p className="text-lg font-medium text-slate-200">
            {segmentMeta ? segmentMeta.name : 'Unknown Segment'}
          </p>
          {autoSelected && (
            <p className="mt-1 text-xs text-slate-500">Busiest segment right now. Select another on the map.</p>
          )}
        </div>
        
        <div className="grid grid-cols-2 gap-4">
          <div className="bg-slate-800/50 p-3 rounded-lg border border-slate-700/50">
            <div className="flex items-center gap-2 text-slate-400 mb-1">
              <Activity className="w-4 h-4" />
              <span className="text-xs font-medium">Avg Speed</span>
            </div>
            <p className="text-2xl font-bold text-slate-100">
              {trafficData.average_speed_kmh.toFixed(1)} <span className="text-sm font-normal text-slate-400">km/h</span>
            </p>
          </div>
          
          <div className="bg-slate-800/50 p-3 rounded-lg border border-slate-700/50">
            <div className="flex items-center gap-2 text-slate-400 mb-1">
              <Car className="w-4 h-4" />
              <span className="text-xs font-medium">Vehicle Count</span>
            </div>
            <p className="text-2xl font-bold text-slate-100">
              {trafficData.vehicle_count}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 text-xs text-slate-500 mt-auto pt-4">
          <Clock className="w-3.5 h-3.5" />
          <span>Last recorded: {new Date(trafficData.recorded_at).toLocaleTimeString()}</span>
        </div>
      </CardContent>
    </Card>
  );
}
