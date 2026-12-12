import { useAlerts, useUpcomingPredictions, useInsights, useSegment, useCameras } from '../../../api/queries';
import { Spinner } from '../../../components/ui/Spinner';
import { ArrowRight, BrainCircuit, Video } from 'lucide-react';
import { Link } from 'react-router-dom';
import { isOperatorRole } from '../../../api/roles';
import { useAuth } from '../../../contexts/AuthContext';
import { SEVERITY_COLOR, SectionHeading, humanize } from '../../../components/ui/primitives';

const block = 'rounded-md border border-slate-800 bg-slate-950/40 p-4';

export function OperationsPanel({ segmentId }: { segmentId: string }) {
  const { data: alerts, isLoading: alertsLoading } = useAlerts(segmentId, { status: 'ACTIVE' });
  const { isLoading: predsLoading } = useUpcomingPredictions(segmentId);
  const { role } = useAuth();
  const canViewInsights = isOperatorRole(role);
  const { data: insight, isLoading: insightLoading } = useInsights(segmentId, canViewInsights);
  const { data: segment, isLoading: segmentLoading } = useSegment(segmentId);
  const { data: cameras } = useCameras();

  const activeAlerts = alerts?.filter((a) => a.status === 'ACTIVE') || [];
  const camera = segment?.camera_id ? cameras?.find((c) => c.id === segment.camera_id) : undefined;

  return (
    <div className="space-y-6">
      <section>
        <SectionHeading
          action={activeAlerts.length > 0 && <span className="text-sm font-medium text-red-300">{activeAlerts.length} active</span>}
        >
          Alerts here
        </SectionHeading>
        {alertsLoading ? (
          <div className="flex justify-center p-2"><Spinner size={16} /></div>
        ) : activeAlerts.length > 0 ? (
          <ul className="space-y-2">
            {activeAlerts.slice(0, 3).map((alert) => (
              <li key={alert.id}>
                <Link
                  to={`/alerts?alert_id=${alert.id}`}
                  className="relative block overflow-hidden rounded-md border border-slate-800 bg-slate-950/40 pl-4 pr-3 py-2.5 hover:border-slate-600"
                >
                  <span aria-hidden="true" className="absolute left-0 top-0 bottom-0 w-1" style={{ backgroundColor: SEVERITY_COLOR[alert.severity] ?? '#80888f' }} />
                  <span className="block text-sm font-medium text-slate-100">{alert.title}</span>
                  <span className="block text-xs text-slate-400">
                    {humanize(alert.severity)}{alert.alert_type ? `, ${humanize(alert.alert_type).toLowerCase()}` : ''}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-slate-500">No active alerts for this segment.</p>
        )}
      </section>

      <section>
        <SectionHeading>Forecast</SectionHeading>
        {predsLoading ? (
          <div className="flex justify-center p-2"><Spinner size={16} /></div>
        ) : (
          <div className={`${block} flex items-center justify-between gap-3`}>
            <p className="text-sm text-slate-300">Forecast this segment 15 to 60 minutes ahead.</p>
            <Link to={`/predictions?segment=${segmentId}`} className="btn btn-sm btn-secondary shrink-0">
              Open Prediction Center <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
            </Link>
          </div>
        )}
      </section>

      <section>
        <SectionHeading>
          <span className="inline-flex items-center gap-2">
            <BrainCircuit className="w-4 h-4 text-indigo-300" aria-hidden="true" /> AI Insight
          </span>
        </SectionHeading>
        {!canViewInsights ? (
          <p className="text-sm text-slate-500">AI insights are available to traffic controllers and administrators.</p>
        ) : insightLoading ? (
          <div className="flex justify-center p-2"><Spinner size={16} /></div>
        ) : insight ? (
          <div className={`${block} border-indigo-400/25`}>
            <p className="text-xs">
              <span className="font-semibold" style={{ color: SEVERITY_COLOR[insight.risk_level] }}>{humanize(insight.risk_level)} risk</span>
              {insight.insight_type && <span className="ml-2 text-indigo-200">{humanize(insight.insight_type)}</span>}
            </p>
            <p className="mt-1 text-[15px] font-semibold text-slate-100">{insight.title}</p>
            <p className="mt-1 text-sm text-slate-300 leading-relaxed">{insight.recommendation}</p>
          </div>
        ) : (
          <p className="text-sm text-slate-500">No AI insights generated yet.</p>
        )}
      </section>

      {!segmentLoading && segment?.camera_id && (
        <section>
          <SectionHeading>Linked camera</SectionHeading>
          <div className={`${block} flex items-center gap-3 text-sm text-slate-300`}>
            <Video className="w-4 h-4 text-slate-400" aria-hidden="true" />
            <span className="font-medium text-slate-100">{camera?.name ?? 'Camera'}</span>
            {camera?.location_name && <span className="text-slate-500 truncate">{camera.location_name}</span>}
          </div>
        </section>
      )}
    </div>
  );
}
