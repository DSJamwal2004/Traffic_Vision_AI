import { useRouteComparison } from '../../api/queries';
import { Spinner } from '../../components/ui/Spinner';
import { Trophy, AlertTriangle, ArrowRight, Info } from 'lucide-react';

interface Props {
  routeIds: string[];
  onSelectRecommended: (id: string) => void;
}

export function RouteComparisonView({ routeIds, onSelectRecommended }: Props) {
  const { data: comparison, isLoading, isError } = useRouteComparison(routeIds);

  if (routeIds.length < 2) {
    return (
      <div className="bg-slate-900/90 backdrop-blur-md border border-slate-700 rounded-xl p-4 shadow-xl text-center text-sm text-slate-400">
        Select at least 2 routes to compare.
      </div>
    );
  }

  if (isLoading) {
    return (
      <div className="bg-slate-900/90 backdrop-blur-md border border-slate-700 rounded-xl p-8 shadow-xl flex flex-col items-center gap-4">
        <Spinner size={32} />
        <span className="text-sm font-medium text-slate-400">Comparing routes...</span>
      </div>
    );
  }

  if (isError || !comparison) {
    return (
      <div className="bg-slate-900/90 backdrop-blur-md border border-red-900/50 text-red-400 rounded-xl p-4 shadow-xl flex gap-2 items-center text-sm">
        <AlertTriangle className="w-4 h-4" /> Failed to perform route comparison.
      </div>
    );
  }

  const getCongestionColor = (level: string | null) => {
    switch (level) {
      case 'FREE_FLOW':
      case 'LIGHT': return 'text-green-400';
      case 'MODERATE': return 'text-yellow-400';
      case 'HEAVY': return 'text-orange-400';
      case 'STANDSTILL': return 'text-red-400';
      default: return 'text-slate-400';
    }
  };

  const formatMinutes = (mins: number) => {
    if (mins < 60) return `${Math.round(mins)} min`;
    const h = Math.floor(mins / 60);
    const m = Math.round(mins % 60);
    return `${h}h ${m}m`;
  };

  // The recommended route from backend
  const recommendedRoute = comparison.routes.find(r => r.route_id === comparison.recommended_route_id);

  return (
    <div className="bg-slate-900/95 backdrop-blur-xl border border-slate-700 rounded-xl shadow-2xl p-4 flex flex-col md:flex-row gap-4">
      
      {/* Recommendation Panel */}
      <div className="md:w-1/3 bg-blue-900/20 border border-blue-500/30 rounded-lg p-4 flex flex-col">
        <h3 className="text-xs font-semibold text-blue-400 uppercase tracking-wider mb-2 flex items-center gap-1">
          <Trophy className="w-4 h-4" /> Recommended Route
        </h3>
        
        {recommendedRoute ? (
          <>
            <div className="text-lg font-bold text-slate-100 mb-1">{recommendedRoute.route_name}</div>
            <div className="text-2xl font-black text-blue-400 mb-2">{formatMinutes(recommendedRoute.estimated_travel_minutes)}</div>
            
            <div className="text-sm text-slate-300 mt-2 bg-slate-950/50 p-3 rounded-md border border-slate-800/50 flex gap-2">
              <Info className="w-4 h-4 text-slate-400 flex-none mt-0.5" />
              <p className="leading-snug">{recommendedRoute.recommendation_reason}</p>
            </div>
            
            <button 
              onClick={() => onSelectRecommended(recommendedRoute.route_id)}
              className="mt-4 w-full bg-blue-600 hover:bg-blue-500 text-white font-medium py-2 rounded text-sm transition-colors flex items-center justify-center gap-2"
            >
              Select Route <ArrowRight className="w-4 h-4" />
            </button>
          </>
        ) : (
          <div className="text-sm text-slate-400">No recommendation available.</div>
        )}
      </div>

      {/* Comparison Scrollable List (Cards for mobile, acts like a table on desktop) */}
      <div className="md:w-2/3 flex overflow-x-auto pb-2 gap-3 snap-x">
        {comparison.routes.map(r => {
          const isRecommended = r.route_id === comparison.recommended_route_id;
          return (
            <div 
              key={r.route_id} 
              className={`snap-center flex-none w-64 p-4 rounded-lg border flex flex-col ${
                isRecommended 
                  ? 'bg-slate-800/80 border-blue-500/50 ring-1 ring-blue-500/30' 
                  : 'bg-slate-950 border-slate-800'
              }`}
            >
              <div className="flex justify-between items-start mb-2">
                <h4 className="font-semibold text-slate-200 truncate pr-2">{r.route_name}</h4>
                <span className="text-xs font-bold px-2 py-0.5 bg-slate-800 rounded-full text-slate-400">#{r.rank}</span>
              </div>
              
              <div className="mt-2 space-y-3 flex-1">
                <div>
                  <div className="text-xs text-slate-500">Est. Time</div>
                  <div className="font-bold text-slate-200">{formatMinutes(r.estimated_travel_minutes)}</div>
                </div>
                
                <div>
                  <div className="text-xs text-slate-500">Worst Congestion</div>
                  <div className={`font-semibold ${getCongestionColor(r.worst_congestion_level)}`}>
                    {r.worst_congestion_level ? r.worst_congestion_level.replace('_', ' ') : 'UNKNOWN'}
                  </div>
                </div>
                
                <div>
                  <div className="text-xs text-slate-500">Distance</div>
                  <div className="text-sm text-slate-300">{r.total_distance_km.toFixed(1)} km</div>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
