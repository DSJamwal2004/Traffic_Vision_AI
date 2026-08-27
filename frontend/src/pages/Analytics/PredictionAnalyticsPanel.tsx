import { useState } from 'react';
import { usePredictionAnalytics } from '../../api/queries';
import { useAuth } from '../../contexts/AuthContext';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Spinner } from '../../components/ui/Spinner';
import { ErrorState } from '../../components/ui/ErrorState';
import { Zap, CheckCircle2, XCircle } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

export function PredictionAnalyticsPanel() {
  const { role } = useAuth();
  const isAuthorized = role === 'ADMIN' || role === 'TRAFFIC_CONTROLLER';
  const navigate = useNavigate();
  
  const [segmentId, setSegmentId] = useState('');
  const [status, setStatus] = useState('');

  const { data, isLoading, isError, refetch } = usePredictionAnalytics(
    isAuthorized,
    segmentId || undefined,
    status || undefined
  );

  if (!isAuthorized) {
    return (
      <div className="h-96 flex items-center justify-center border border-dashed border-red-900/50 rounded-xl bg-red-950/20 text-red-400">
        You do not have permission to view prediction analytics.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      
      {/* Filters */}
      <Card className="bg-slate-900 border-slate-800">
        <CardContent className="p-4 flex flex-col md:flex-row gap-4">
          <div className="flex-1">
            <label className="block text-xs font-medium text-slate-400 mb-1">Segment ID (Optional)</label>
            <input 
              type="text"
              placeholder="e.g. 123e4567-e89b-12d3..."
              value={segmentId}
              onChange={(e) => setSegmentId(e.target.value)}
              className="w-full bg-slate-950 border border-slate-700 rounded-md p-2 text-sm text-slate-200 focus:border-purple-500 focus:outline-none"
            />
          </div>
          <div className="w-full md:w-64">
            <label className="block text-xs font-medium text-slate-400 mb-1">Status</label>
            <select
              value={status}
              onChange={(e) => setStatus(e.target.value)}
              className="w-full bg-slate-950 border border-slate-700 rounded-md p-2 text-sm text-slate-200 focus:border-purple-500 focus:outline-none"
            >
              <option value="">All Statuses</option>
              <option value="COMPLETED">Completed</option>
              <option value="PENDING">Pending</option>
              <option value="FAILED">Failed</option>
            </select>
          </div>
        </CardContent>
      </Card>

      {isLoading ? (
        <div className="h-64 flex justify-center items-center"><Spinner size={32} /></div>
      ) : isError || !data ? (
        <ErrorState message="Failed to load prediction analytics" onRetry={refetch} />
      ) : (
        <>
          {/* KPIs */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <Card className="bg-slate-900 border-slate-800">
              <CardContent className="p-6">
                <p className="text-xs font-medium text-slate-400 mb-1">Total Predictions</p>
                <h3 className="text-2xl font-bold text-slate-100">{data.total_predictions}</h3>
              </CardContent>
            </Card>
            <Card className="bg-slate-900 border-slate-800">
              <CardContent className="p-6">
                <div className="flex justify-between items-start">
                  <div>
                    <p className="text-xs font-medium text-slate-400 mb-1">Completed</p>
                    <h3 className="text-2xl font-bold text-slate-100">{data.completed}</h3>
                  </div>
                  <CheckCircle2 className="w-5 h-5 text-green-500" />
                </div>
              </CardContent>
            </Card>
            <Card className="bg-slate-900 border-slate-800">
              <CardContent className="p-6">
                <div className="flex justify-between items-start">
                  <div>
                    <p className="text-xs font-medium text-slate-400 mb-1">Failed</p>
                    <h3 className="text-2xl font-bold text-slate-100">{data.failed}</h3>
                  </div>
                  <XCircle className="w-5 h-5 text-red-500" />
                </div>
              </CardContent>
            </Card>
            <Card className="bg-slate-900 border-slate-800">
              <CardContent className="p-6">
                <div className="flex justify-between items-start">
                  <div>
                    <p className="text-xs font-medium text-slate-400 mb-1">Completion Rate</p>
                    <h3 className="text-2xl font-bold text-slate-100">
                      {(data.completion_rate * 100).toFixed(1)}%
                    </h3>
                  </div>
                  <Zap className="w-5 h-5 text-purple-500" />
                </div>
              </CardContent>
            </Card>
          </div>

          {/* Details Table */}
          <Card className="bg-slate-900 border-slate-800">
            <CardHeader>
              <CardTitle>Recent Predictions</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="overflow-x-auto">
                <table className="w-full text-sm text-left">
                  <thead className="text-xs text-slate-400 uppercase bg-slate-950 border-b border-slate-800">
                    <tr>
                      <th className="px-4 py-3">Requested At</th>
                      <th className="px-4 py-3">Segment</th>
                      <th className="px-4 py-3">Horizon</th>
                      <th className="px-4 py-3">Status</th>
                      <th className="px-4 py-3 text-right">Confidence</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.predictions.length === 0 ? (
                      <tr>
                        <td colSpan={5} className="px-4 py-8 text-center text-slate-500">
                          No predictions found.
                        </td>
                      </tr>
                    ) : (
                      data.predictions.map((pred) => (
                        <tr key={pred.id} className="border-b border-slate-800/50 hover:bg-slate-800/20 transition-colors">
                          <td className="px-4 py-3 text-slate-300">
                            {new Date(pred.requested_at).toLocaleString()}
                          </td>
                          <td className="px-4 py-3">
                            <button 
                              onClick={() => navigate(`/predictions?segment=${pred.segment_id}`)}
                              className="text-blue-400 hover:text-blue-300 font-mono text-xs transition-colors"
                            >
                              {pred.segment_id.substring(0, 8)}...
                            </button>
                          </td>
                          <td className="px-4 py-3 text-slate-300">+{pred.horizon_minutes}m</td>
                          <td className="px-4 py-3">
                            <span className={`inline-flex items-center gap-1 px-2 py-1 rounded-full text-xs font-medium ${
                              pred.status === 'COMPLETED' ? 'bg-green-500/10 text-green-400' :
                              pred.status === 'FAILED' ? 'bg-red-500/10 text-red-400' :
                              'bg-yellow-500/10 text-yellow-400'
                            }`}>
                              {pred.status}
                            </span>
                          </td>
                          <td className="px-4 py-3 text-right text-slate-300 font-mono">
                            {pred.confidence_score !== null ? `${(pred.confidence_score * 100).toFixed(1)}%` : 'N/A'}
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
