import { useSegmentTrends } from '../../../api/queries';
import { useAuth } from '../../../contexts/AuthContext';
import { Spinner } from '../../../components/ui/Spinner';
import { TrendingUp, TrendingDown, Minus, Activity } from 'lucide-react';
import type { TrendDirection } from '../../../api/models';

export function TrendsPanel({ segmentId }: { segmentId: string }) {
  const { role } = useAuth();
  
  // RBAC: Only ADMIN and TRAFFIC_CONTROLLER can view trends
  const isAuthorized = role === 'ADMIN' || role === 'TRAFFIC_CONTROLLER';

  const { data: trends, isLoading, isError } = useSegmentTrends(segmentId, isAuthorized);

  if (!isAuthorized) {
    // Hide panel entirely for PUBLIC_USER as per requirements
    return null;
  }

  if (isLoading) {
    return (
      <div className="border border-slate-800 rounded-lg p-4 flex justify-center">
        <Spinner size={24} />
      </div>
    );
  }

  if (isError || !trends) {
    return (
      <div className="border border-slate-800 rounded-lg p-4 text-center text-sm text-slate-400">
        Trend data unavailable.
      </div>
    );
  }

  const renderTrendIcon = (direction: TrendDirection) => {
    switch (direction) {
      case 'INCREASING': return <TrendingUp className="w-4 h-4 text-red-400" />;
      case 'DECREASING': return <TrendingDown className="w-4 h-4 text-green-400" />;
      case 'STABLE': return <Minus className="w-4 h-4 text-slate-400" />;
      default: return null;
    }
  };


  return (
    <div className="border border-slate-800 rounded-lg bg-slate-950 p-4">
      <h3 className="text-sm font-semibold text-slate-300 mb-4 flex items-center gap-2">
        <Activity className="w-4 h-4 text-purple-400" /> Hourly Trends
      </h3>
      
      {trends.hourly_trends && trends.hourly_trends.length > 0 ? (
        <div className="space-y-2 max-h-48 overflow-y-auto pr-2 custom-scrollbar">
          {trends.hourly_trends.map((ht, idx) => (
            <div key={idx} className="bg-slate-900 p-2 rounded border border-slate-800 flex items-center justify-between">
              <div className="text-xs text-slate-400">
                {ht.hour_of_day.toString().padStart(2, '0')}:00
              </div>
              <div className="flex items-center gap-4 text-sm">
                <span className="text-slate-200">{ht.current_avg_vehicle_count} veh</span>
                <span className="w-16 flex justify-end">
                  {renderTrendIcon(ht.trend_direction)}
                </span>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="text-xs text-slate-500 text-center py-4">No hourly trends available.</div>
      )}
    </div>
  );
}
