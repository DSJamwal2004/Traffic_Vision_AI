import { useAlerts, useUpcomingPredictions, useInsights, useSegment } from '../../../api/queries';
import { Spinner } from '../../../components/ui/Spinner';
import { AlertCircle, BrainCircuit, LineChart, Video } from 'lucide-react';
import { Link } from 'react-router-dom';


export function OperationsPanel({ segmentId }: { segmentId: string }) {
  const { data: alerts, isLoading: alertsLoading } = useAlerts(segmentId);
  const { isLoading: predsLoading } = useUpcomingPredictions(segmentId);
  const { data: insight, isLoading: insightLoading } = useInsights(segmentId);
  const { data: segment, isLoading: segmentLoading } = useSegment(segmentId);

  const activeAlerts = alerts?.filter(a => a.status === 'ACTIVE') || [];

  return (
    <div className="space-y-4">
      {/* ALERTS PREVIEW */}
      <div className="border border-slate-800 rounded-lg bg-slate-950 p-4">
        <h3 className="text-sm font-semibold text-slate-300 mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-4 h-4 text-orange-400" /> Active Alerts
          </div>
          {activeAlerts.length > 0 && (
            <span className="bg-red-500/20 text-red-400 text-xs px-2 py-0.5 rounded-full font-medium">
              {activeAlerts.length}
            </span>
          )}
        </h3>
        {alertsLoading ? (
          <div className="flex justify-center p-2"><Spinner size={16} /></div>
        ) : activeAlerts.length > 0 ? (
          <div className="space-y-2">
            {activeAlerts.slice(0, 3).map(alert => (
              <div key={alert.id} className="text-sm border-l-2 border-orange-500 pl-2 py-1">
                <div className="font-medium text-slate-200">{alert.title}</div>
                <div className="text-xs text-slate-400">{alert.severity} • {alert.alert_type}</div>
              </div>
            ))}
          </div>
        ) : (
          <div className="text-sm text-slate-500 text-center py-2">No active alerts for this segment.</div>
        )}
      </div>

      <div className="border border-slate-800 rounded-lg bg-slate-950 p-4">
        <h3 className="text-sm font-semibold text-slate-300 mb-3 flex items-center gap-2">
          <LineChart className="w-4 h-4 text-blue-400" /> Forecast Availability
        </h3>
        {predsLoading ? (
          <div className="flex justify-center p-2"><Spinner size={16} /></div>
        ) : (
          <div className="text-sm text-slate-300">
            <p className="mb-2">View explicit predictions via the Prediction Center.</p>
            <Link 
              to={`/predictions?segment=${segmentId}`}
              className="inline-block bg-blue-600/20 text-blue-400 hover:bg-blue-600/30 transition-colors px-3 py-1.5 rounded text-xs"
            >
              Open Prediction Center
            </Link>
          </div>
        )}
      </div>

      {/* AI INSIGHT */}
      <div className="border border-slate-800 rounded-lg bg-slate-950 p-4">
        <h3 className="text-sm font-semibold text-slate-300 mb-3 flex items-center gap-2">
          <BrainCircuit className="w-4 h-4 text-indigo-400" /> AI Insight
        </h3>
        {insightLoading ? (
          <div className="flex justify-center p-2"><Spinner size={16} /></div>
        ) : insight ? (
          <div className="space-y-2">
            <div className="font-medium text-sm text-slate-200">{insight.title}</div>
            <div className="text-xs text-slate-300 bg-slate-900 p-2 rounded border border-slate-800">
              {insight.recommendation}
            </div>
            <div className="flex justify-between items-center text-xs mt-2">
              <span className="text-slate-500">{insight.insight_type}</span>
              <span className={`px-1.5 py-0.5 rounded-sm ${
                insight.risk_level === 'CRITICAL' ? 'bg-red-500/20 text-red-400' :
                insight.risk_level === 'HIGH' ? 'bg-orange-500/20 text-orange-400' :
                insight.risk_level === 'MEDIUM' ? 'bg-yellow-500/20 text-yellow-400' :
                'bg-green-500/20 text-green-400'
              }`}>
                {insight.risk_level} RISK
              </span>
            </div>
          </div>
        ) : (
          <div className="text-sm text-slate-500 text-center py-2">No AI insights generated yet.</div>
        )}
      </div>

      {/* CAMERA INFO */}
      {!segmentLoading && segment?.camera_id && (
        <div className="border border-slate-800 rounded-lg bg-slate-950 p-4">
          <h3 className="text-sm font-semibold text-slate-300 mb-3 flex items-center gap-2">
            <Video className="w-4 h-4 text-emerald-400" /> Linked Camera
          </h3>
          <div className="text-sm text-slate-300 flex items-center justify-between">
            <span>Camera ID: {segment.camera_id.substring(0, 8)}...</span>
            <span className="bg-emerald-500/10 text-emerald-400 px-2 py-0.5 rounded text-xs">Installed</span>
          </div>
        </div>
      )}
    </div>
  );
}
