import { useLatestReading } from '../../../api/queries';
import { Spinner } from '../../../components/ui/Spinner';
import { Activity, Car, Clock } from 'lucide-react';

export function CurrentState({ segmentId }: { segmentId: string }) {
  const { data: reading, isLoading, isError } = useLatestReading(segmentId);

  if (isLoading) {
    return (
      <div className="border border-slate-800 rounded-lg p-4 flex justify-center">
        <Spinner size={24} />
      </div>
    );
  }

  if (isError || !reading) {
    return (
      <div className="border border-slate-800 rounded-lg p-4 text-center text-sm text-slate-400">
        Current reading unavailable.
      </div>
    );
  }

  const getCongestionColor = (level: string) => {
    switch (level) {
      case 'FREE_FLOW':
      case 'LIGHT': return 'text-green-400';
      case 'MODERATE': return 'text-yellow-400';
      case 'HEAVY': return 'text-orange-400';
      case 'STANDSTILL': return 'text-red-400';
      default: return 'text-slate-400';
    }
  };

  return (
    <div className="border border-slate-800 rounded-lg bg-slate-950 p-4">
      <h3 className="text-sm font-semibold text-slate-300 mb-4 flex items-center gap-2">
        <Activity className="w-4 h-4" /> Current State
      </h3>
      
      <div className="grid grid-cols-2 gap-4">
        <div>
          <div className="text-xs text-slate-500 mb-1">Status</div>
          <div className={`font-semibold ${getCongestionColor(reading.congestion_level)}`}>
            {reading.congestion_level.replace('_', ' ')}
          </div>
        </div>
        <div>
          <div className="text-xs text-slate-500 mb-1">Avg Speed</div>
          <div className="font-semibold text-slate-200">
            {reading.average_speed_kmh.toFixed(1)} km/h
          </div>
        </div>
        <div>
          <div className="text-xs text-slate-500 mb-1">Vehicles Detected</div>
          <div className="font-semibold text-slate-200 flex items-center gap-1">
            <Car className="w-3 h-3 text-slate-400" />
            {reading.vehicle_count}
          </div>
        </div>
        <div>
          <div className="text-xs text-slate-500 mb-1">Last Updated</div>
          <div className="font-semibold text-slate-200 flex items-center gap-1 text-sm">
            <Clock className="w-3 h-3 text-slate-400" />
            {new Date(reading.recorded_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
          </div>
        </div>
      </div>
    </div>
  );
}
