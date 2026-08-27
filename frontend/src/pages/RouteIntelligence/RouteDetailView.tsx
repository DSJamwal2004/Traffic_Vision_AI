import { useRoute, useRouteTraffic, useRouteEstimate } from '../../api/queries';
import { Spinner } from '../../components/ui/Spinner';
import { Clock, Navigation, AlertTriangle, Info } from 'lucide-react';

interface Props {
  routeId: string;
}

export function RouteDetailView({ routeId }: Props) {
  const { data: route, isLoading: routeLoading, isError: routeError } = useRoute(routeId);
  const { data: traffic, isLoading: trafficLoading } = useRouteTraffic(routeId);
  const { data: estimate, isLoading: estimateLoading } = useRouteEstimate(routeId);

  if (routeLoading) {
    return (
      <div className="bg-slate-900/90 backdrop-blur-md border border-slate-700 rounded-xl p-4 shadow-xl flex justify-center">
        <Spinner size={24} />
      </div>
    );
  }

  if (routeError || !route) {
    return (
      <div className="bg-slate-900/90 backdrop-blur-md border border-red-900/50 text-red-400 rounded-xl p-4 shadow-xl flex gap-2 items-center text-sm">
        <AlertTriangle className="w-4 h-4" /> Failed to load route details.
      </div>
    );
  }

  const getCongestionColor = (level: string | null) => {
    switch (level) {
      case 'FREE_FLOW':
      case 'LIGHT': return 'text-green-400 bg-green-400/10 border-green-400/20';
      case 'MODERATE': return 'text-yellow-400 bg-yellow-400/10 border-yellow-400/20';
      case 'HEAVY': return 'text-orange-400 bg-orange-400/10 border-orange-400/20';
      case 'STANDSTILL': return 'text-red-400 bg-red-400/10 border-red-400/20';
      default: return 'text-slate-400 bg-slate-800 border-slate-700';
    }
  };

  const formatMinutes = (mins: number) => {
    if (mins < 60) return `${Math.round(mins)} min`;
    const h = Math.floor(mins / 60);
    const m = Math.round(mins % 60);
    return `${h}h ${m}m`;
  };

  return (
    <div className="bg-slate-900/95 backdrop-blur-xl border border-slate-700 rounded-xl shadow-2xl flex flex-col md:flex-row divide-y md:divide-y-0 md:divide-x divide-slate-800">
      
      {/* Route Info */}
      <div className="p-4 md:w-1/3 flex flex-col justify-center">
        <div className="flex items-center gap-2 mb-1">
          <Navigation className="w-4 h-4 text-blue-400" />
          <h3 className="text-lg font-bold text-slate-100">{route.name}</h3>
        </div>
        <div className="text-xs text-slate-400 mt-2 space-y-1">
          <p><span className="font-semibold text-slate-300">From:</span> {route.origin_name}</p>
          <p><span className="font-semibold text-slate-300">To:</span> {route.destination_name}</p>
          <p className="pt-1">{route.total_distance_km.toFixed(1)} km total distance</p>
        </div>
      </div>

      {/* Estimate */}
      <div className="p-4 md:w-1/3 flex flex-col justify-center">
        <h4 className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2 flex items-center gap-1">
          <Clock className="w-3 h-3" /> Estimated Travel Time
        </h4>
        {estimateLoading ? (
          <Spinner size={20} />
        ) : estimate ? (
          <div>
            <span className="text-3xl font-bold text-slate-100">
              {formatMinutes(estimate.estimated_travel_minutes)}
            </span>
            <div className="text-xs text-slate-400 mt-1 flex items-center gap-1">
              <Info className="w-3 h-3" />
              Based on {estimate.segments_with_readings}/{estimate.segment_count} segment readings
            </div>
          </div>
        ) : (
          <span className="text-sm text-slate-500">Estimate unavailable</span>
        )}
      </div>

      {/* Traffic */}
      <div className="p-4 md:w-1/3 flex flex-col justify-center">
        <h4 className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2">
          Current Route Traffic
        </h4>
        {trafficLoading ? (
          <Spinner size={20} />
        ) : traffic ? (
          <div>
            <span className={`px-2.5 py-1 rounded-md text-sm font-semibold border inline-block mb-2 ${getCongestionColor(traffic.worst_congestion_level)}`}>
              Worst: {traffic.worst_congestion_level ? traffic.worst_congestion_level.replace('_', ' ') : 'UNKNOWN'}
            </span>
            <div className="text-xs text-slate-400">
              Conditions reported on {traffic.segments_with_readings} of {traffic.segment_count} segments.
            </div>
          </div>
        ) : (
          <span className="text-sm text-slate-500">Traffic data unavailable</span>
        )}
      </div>
      
    </div>
  );
}
