import { useFullReport } from '../../api/queries';
import { useAuth } from '../../contexts/AuthContext';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Spinner } from '../../components/ui/Spinner';
import { ErrorState } from '../../components/ui/ErrorState';
import { Network, AlertTriangle, Activity, Zap, Clock } from 'lucide-react';

interface Props {
  fromDt: string;
  toDt: string;
}

export function SystemReportPanel({ fromDt, toDt }: Props) {
  const { role } = useAuth();
  const isAuthorized = role === 'ADMIN' || role === 'TRAFFIC_CONTROLLER';

  const { data, isLoading, isError, refetch } = useFullReport(isAuthorized, fromDt, toDt);

  if (isLoading) {
    return (
      <div className="flex h-64 items-center justify-center bg-slate-900 border border-slate-800 rounded-xl">
        <Spinner size={32} />
      </div>
    );
  }

  if (isError || !data) {
    return (
      <div className="h-64 bg-slate-900 border border-slate-800 rounded-xl p-4">
        <ErrorState message="Failed to load full system report" onRetry={refetch} />
      </div>
    );
  }

  const totalAlerts = Object.values(data.active_alerts_by_severity).reduce((acc, curr) => acc + curr, 0);

  return (
    <div className="space-y-6">
      <Card className="bg-slate-900 border-slate-800">
        <CardHeader>
          <CardTitle className="text-blue-400">System Analytics Summary</CardTitle>
          <p className="text-xs text-slate-400">Metrics aggregated over the selected period.</p>
        </CardHeader>
        <CardContent className="space-y-6">
          
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            
            <div className="bg-slate-950 p-4 rounded-lg border border-slate-800 flex items-center gap-4">
              <div className="w-10 h-10 rounded-full bg-blue-900/30 flex items-center justify-center shrink-0">
                <Network className="w-5 h-5 text-blue-400" />
              </div>
              <div>
                <p className="text-xs text-slate-400 mb-1">Active Segment Count</p>
                <p className="text-xl font-bold text-slate-100">{data.active_segment_count}</p>
              </div>
            </div>

            <div className="bg-slate-950 p-4 rounded-lg border border-slate-800 flex items-center gap-4">
              <div className="w-10 h-10 rounded-full bg-purple-900/30 flex items-center justify-center shrink-0">
                <Zap className="w-5 h-5 text-purple-400" />
              </div>
              <div>
                <p className="text-xs text-slate-400 mb-1">Prediction Completion</p>
                <p className="text-xl font-bold text-slate-100">
                  {(data.prediction_completion_rate * 100).toFixed(1)}%
                </p>
              </div>
            </div>

            <div className="bg-slate-950 p-4 rounded-lg border border-slate-800 flex items-center gap-4">
              <div className="w-10 h-10 rounded-full bg-yellow-900/30 flex items-center justify-center shrink-0">
                <Clock className="w-5 h-5 text-yellow-400" />
              </div>
              <div>
                <p className="text-xs text-slate-400 mb-1">Busiest Hour (Volume)</p>
                <p className="text-xl font-bold text-slate-100">
                  {data.busiest_hour ? new Date(data.busiest_hour).toLocaleString([], { dateStyle: 'short', timeStyle: 'short' }) : 'N/A'}
                </p>
              </div>
            </div>

            <div className="bg-slate-950 p-4 rounded-lg border border-slate-800 flex items-center gap-4">
              <div className="w-10 h-10 rounded-full bg-orange-900/30 flex items-center justify-center shrink-0">
                <AlertTriangle className="w-5 h-5 text-orange-400" />
              </div>
              <div>
                <p className="text-xs text-slate-400 mb-1">Total Alerts in Period</p>
                <p className="text-xl font-bold text-slate-100">{totalAlerts}</p>
              </div>
            </div>

          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6 pt-4 border-t border-slate-800">
            <div>
              <h4 className="text-sm font-semibold text-slate-300 flex items-center gap-2 mb-4">
                <AlertTriangle className="w-4 h-4 text-slate-400" />
                Alerts by Severity
              </h4>
              <div className="space-y-3">
                {Object.entries(data.active_alerts_by_severity).map(([severity, count]) => (
                  <div key={severity} className="flex justify-between items-center bg-slate-950 p-2 px-3 rounded text-sm">
                    <span className="text-slate-400">{severity}</span>
                    <span className="font-mono font-medium text-slate-200">{count}</span>
                  </div>
                ))}
              </div>
            </div>
            
            <div>
              <h4 className="text-sm font-semibold text-slate-300 flex items-center gap-2 mb-4">
                <Activity className="w-4 h-4 text-slate-400" />
                Congestion Distribution
              </h4>
              <div className="space-y-3">
                {Object.entries(data.congestion_distribution).map(([level, count]) => (
                  <div key={level} className="flex justify-between items-center bg-slate-950 p-2 px-3 rounded text-sm">
                    <span className="text-slate-400">{level.replace('_', ' ')}</span>
                    <span className="font-mono font-medium text-slate-200">{count}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
          
        </CardContent>
      </Card>
    </div>
  );
}
