import { useState } from 'react';
import { usePredictionAnalytics, useSegments } from '../../api/queries';
import { useAuth } from '../../contexts/AuthContext';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Skeleton } from '../../components/ui/Skeleton';
import { ErrorState } from '../../components/ui/ErrorState';
import { EmptyState, Stat, StatusPill, humanize } from '../../components/ui/primitives';
import { Lock, TrendingUp } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

const STATUS_TONE = { COMPLETED: 'green', FAILED: 'red', PENDING: 'amber' } as const;

export function PredictionAnalyticsPanel() {
  const { role } = useAuth();
  const isAuthorized = role === 'ADMIN' || role === 'TRAFFIC_CONTROLLER';
  const navigate = useNavigate();

  const [segmentId, setSegmentId] = useState('');
  const [status, setStatus] = useState('');
  const { data: segments } = useSegments();
  const segmentName = (id: string) => segments?.find((s) => s.id === id)?.name ?? 'Unknown segment';

  const { data, isLoading, isError, refetch } = usePredictionAnalytics(
    isAuthorized,
    segmentId || undefined,
    status || undefined
  );

  if (!isAuthorized) {
    return (
      <div className="rounded-md border border-dashed border-slate-800">
        <EmptyState icon={Lock} title="Prediction analytics are for controllers" hint="Ask an administrator for the traffic controller role to see them." />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row gap-4">
        <div className="flex-1 md:max-w-md">
          <label htmlFor="predictionanalyticspanel-segment" className="field-label">Segment</label>
          <select id="predictionanalyticspanel-segment" value={segmentId} onChange={(e) => setSegmentId(e.target.value)} className="field">
            <option value="">All segments</option>
            {segments?.map((s) => (
              <option key={s.id} value={s.id}>{s.name}</option>
            ))}
          </select>
        </div>
        <div className="w-full md:w-56">
          <label htmlFor="predictionanalyticspanel-status" className="field-label">Status</label>
          <select id="predictionanalyticspanel-status" value={status} onChange={(e) => setStatus(e.target.value)} className="field">
            <option value="">Any status</option>
            <option value="COMPLETED">Completed</option>
            <option value="PENDING">Pending</option>
            <option value="FAILED">Failed</option>
          </select>
        </div>
      </div>

      {isLoading ? (
        <div className="space-y-6" aria-busy="true">
          <Skeleton className="h-28 w-full rounded-md" />
          <Skeleton className="h-64 w-full rounded-md" />
        </div>
      ) : isError || !data ? (
        <ErrorState message="Prediction analytics could not be loaded." onRetry={refetch} />
      ) : (
        <>
          <section
            aria-label="Forecast figures"
            className="grid grid-cols-2 lg:grid-cols-4 rounded-md border border-slate-800 bg-slate-900 divide-x divide-y lg:divide-y-0 divide-slate-800"
          >
            <Stat className="p-5" label="Forecasts requested" value={data.total_predictions} />
            <Stat className="p-5" label="Completed" value={data.completed} tone={data.completed ? 'green' : undefined} />
            <Stat className="p-5" label="Failed" value={data.failed} tone={data.failed ? 'red' : undefined} />
            <Stat className="p-5" label="Completion rate" value={(data.completion_rate * 100).toFixed(1)} unit="%" />
          </section>

          <Card>
            <CardHeader>
              <CardTitle>Recent forecasts</CardTitle>
              <span className="text-sm text-slate-400">Select a row to open the segment in Prediction Center</span>
            </CardHeader>
            <CardContent className="p-0">
              {data.predictions.length === 0 ? (
                <EmptyState icon={TrendingUp} title="No forecasts yet" hint="Forecasts generated in Prediction Center appear here." />
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm text-left">
                    <thead className="text-slate-400 border-b border-slate-800">
                      <tr>
                        <th scope="col" className="px-4 py-3 font-medium">Requested</th>
                        <th scope="col" className="px-4 py-3 font-medium">Segment</th>
                        <th scope="col" className="px-4 py-3 font-medium">Horizon</th>
                        <th scope="col" className="px-4 py-3 font-medium">Status</th>
                        <th scope="col" className="px-4 py-3 font-medium text-right" title="Agreement between the model's trees for each forecast; not a calibrated probability">
                          Model agreement
                        </th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/70">
                      {data.predictions.map((pred) => (
                        <tr
                          key={pred.id}
                          onClick={() => navigate(`/predictions?segment=${pred.segment_id}`)}
                          className="cursor-pointer hover:bg-slate-800/40 transition-colors"
                        >
                          <td className="px-4 py-3 text-slate-300 whitespace-nowrap tabular-nums">
                            {new Date(pred.requested_at).toLocaleString([], { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}
                          </td>
                          <td className="px-4 py-3">
                            <button
                              type="button"
                              onClick={(e) => { e.stopPropagation(); navigate(`/predictions?segment=${pred.segment_id}`); }}
                              className="text-left font-medium text-blue-300 hover:text-blue-200"
                            >
                              {segmentName(pred.segment_id)}
                            </button>
                          </td>
                          <td className="px-4 py-3 text-slate-300 tabular-nums">{pred.horizon_minutes} min</td>
                          <td className="px-4 py-3">
                            <StatusPill tone={STATUS_TONE[pred.status as keyof typeof STATUS_TONE] ?? 'grey'}>{humanize(pred.status)}</StatusPill>
                          </td>
                          <td className="px-4 py-3 text-right text-slate-200 tabular-nums">
                            {pred.confidence_score !== null ? `${(pred.confidence_score * 100).toFixed(1)}%` : 'Not available'}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
