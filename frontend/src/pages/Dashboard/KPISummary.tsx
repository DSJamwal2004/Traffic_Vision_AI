import { Card, CardContent } from '../../components/ui/Card';
import { Skeleton } from '../../components/ui/Skeleton';
import { ErrorState } from '../../components/ui/ErrorState';
import { useAnalyticsSummary } from '../../api/queries';
import { AlertTriangle, Activity, Map, BarChart2 } from 'lucide-react';

export function KPISummary() {
  const { data, isLoading, isError, refetch } = useAnalyticsSummary();

  if (isLoading) {
    return (
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
        {[1, 2, 3, 4].map((i) => (
          <Card key={i}>
            <CardContent className="py-5">
              <Skeleton className="h-4 w-24 mb-3" />
              <Skeleton className="h-8 w-16" />
            </CardContent>
          </Card>
        ))}
      </div>
    );
  }

  if (isError || !data) {
    return (
      <Card className="mb-6 border-red-500/20">
        <ErrorState message="Failed to load KPI summary" onRetry={refetch} />
      </Card>
    );
  }

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
      <Card>
        <CardContent className="flex items-center p-5">
          <div className="w-12 h-12 bg-blue-500/10 rounded-lg flex items-center justify-center mr-4">
            <Map className="w-6 h-6 text-blue-400" />
          </div>
          <div>
            <p className="text-sm font-medium text-slate-400">Total Segments</p>
            <h4 className="text-2xl font-bold text-slate-100">{data.total_segments}</h4>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardContent className="flex items-center p-5">
          <div className="w-12 h-12 bg-yellow-500/10 rounded-lg flex items-center justify-center mr-4">
            <Activity className="w-6 h-6 text-yellow-400" />
          </div>
          <div>
            <p className="text-sm font-medium text-slate-400">Active Alerts</p>
            <h4 className="text-2xl font-bold text-slate-100">{data.active_alerts}</h4>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardContent className="flex items-center p-5">
          <div className="w-12 h-12 bg-red-500/10 rounded-lg flex items-center justify-center mr-4">
            <AlertTriangle className="w-6 h-6 text-red-400" />
          </div>
          <div>
            <p className="text-sm font-medium text-slate-400">Critical Alerts</p>
            <h4 className="text-2xl font-bold text-slate-100">{data.critical_alerts}</h4>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardContent className="flex items-center p-5">
          <div className="w-12 h-12 bg-indigo-500/10 rounded-lg flex items-center justify-center mr-4">
            <BarChart2 className="w-6 h-6 text-indigo-400" />
          </div>
          <div className="flex-1">
            <p className="text-sm font-medium text-slate-400 mb-1">Congestion Profile</p>
            <div className="flex w-full h-2 rounded-full overflow-hidden bg-slate-800">
              {Object.entries(data.congestion_distribution || {}).map(([level, count]) => {
                if (count === 0 || data.total_segments === 0) return null;
                const width = `${(count / data.total_segments) * 100}%`;
                let bgColor = 'bg-slate-500';
                if (level === 'FREE_FLOW' || level === 'LIGHT') bgColor = 'bg-green-500';
                if (level === 'MODERATE') bgColor = 'bg-yellow-500';
                if (level === 'HEAVY') bgColor = 'bg-orange-500';
                if (level === 'STANDSTILL') bgColor = 'bg-red-500';
                return (
                  <div key={level} style={{ width }} className={bgColor} title={`${level}: ${count}`} />
                );
              })}
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
