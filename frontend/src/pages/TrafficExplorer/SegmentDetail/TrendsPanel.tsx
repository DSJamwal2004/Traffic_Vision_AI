import { useSegmentTrends } from '../../../api/queries';
import { useAuth } from '../../../contexts/AuthContext';
import { Spinner } from '../../../components/ui/Spinner';
import { TrendingUp, TrendingDown, Minus } from 'lucide-react';
import { SectionHeading } from '../../../components/ui/primitives';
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
    <section>
      <SectionHeading>Hourly Trends</SectionHeading>
      {trends.hourly_trends && trends.hourly_trends.length > 0 ? (
        <div className="rounded-md border border-slate-800 max-h-56 overflow-y-auto">
          <table className="w-full text-sm">
            <thead className="sticky top-0 bg-slate-900 text-slate-400">
              <tr>
                <th scope="col" className="px-3 py-2 text-left font-medium">Hour</th>
                <th scope="col" className="px-3 py-2 text-right font-medium">Vehicles</th>
                <th scope="col" className="px-3 py-2 text-right font-medium">Against last week</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {trends.hourly_trends.map((ht, idx) => (
                <tr key={idx}>
                  <td className="px-3 py-2 text-slate-400 tabular-nums">{ht.hour_of_day.toString().padStart(2, '0')}:00</td>
                  <td className="px-3 py-2 text-right text-slate-100 tabular-nums">{ht.current_avg_vehicle_count}</td>
                  <td className="px-3 py-2">
                    <span className="flex items-center justify-end gap-1.5 text-slate-300">
                      {renderTrendIcon(ht.trend_direction)}
                      <span className="sr-only">{ht.trend_direction}</span>
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="text-sm text-slate-500">No hourly trends available.</p>
      )}
    </section>
  );
}
