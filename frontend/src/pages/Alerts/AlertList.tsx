import type { AlertRead } from '../../api/models';
import { useSegments } from '../../api/queries';
import { Skeleton } from '../../components/ui/Skeleton';
import {
  ALERT_STATUS_TONE, EmptyState, SEVERITY_COLOR, StatusPill, TimeAgo, humanize,
} from '../../components/ui/primitives';
import { BellOff, MapPin } from 'lucide-react';

interface Props {
  alerts: AlertRead[] | undefined;
  isLoading: boolean;
  selectedAlertId: string | null;
  onSelect: (id: string) => void;
}

export function AlertList({ alerts, isLoading, selectedAlertId, onSelect }: Props) {
  const { data: segments } = useSegments();
  const segmentName = (id: string | null) => (id ? segments?.find((s) => s.id === id)?.name : undefined);

  if (isLoading) {
    return (
      <div className="p-3 space-y-2" aria-busy="true">
        {[0, 1, 2].map((i) => <Skeleton key={i} className="h-[84px] w-full rounded-md" />)}
      </div>
    );
  }

  if (!alerts || alerts.length === 0) {
    return (
      <EmptyState
        icon={BellOff}
        title="No alerts match these filters"
        hint="Clear a filter to see more, or report an incident if something is happening on the road."
      />
    );
  }

  return (
    <ul className="p-3 space-y-2">
      {alerts.map((alert) => {
        const isSelected = selectedAlertId === alert.id;
        const where = segmentName(alert.segment_id);
        return (
          <li key={alert.id}>
            <button
              type="button"
              onClick={() => onSelect(alert.id)}
              aria-current={isSelected ? 'true' : undefined}
              className={`relative w-full overflow-hidden text-left rounded-md border pl-4 pr-3 py-3 transition-colors duration-150 ${
                isSelected
                  ? 'border-blue-500/70 bg-slate-800'
                  : 'border-slate-800 bg-slate-900 hover:border-slate-600 hover:bg-slate-800/60'
              } ${alert.status !== 'ACTIVE' ? 'opacity-80' : ''}`}
            >
              {/* Severity edge: the colour a controller scans for first. */}
              <span
                aria-hidden="true"
                className="absolute left-0 top-0 bottom-0 w-1"
                style={{ backgroundColor: SEVERITY_COLOR[alert.severity] ?? '#80888f' }}
              />
              <span className="flex items-start justify-between gap-3">
                <span className="text-[15px] font-semibold text-slate-100 leading-snug line-clamp-2">
                  {alert.title}
                </span>
                <StatusPill tone={ALERT_STATUS_TONE[alert.status] ?? 'grey'} className="shrink-0">
                  {humanize(alert.status)}
                </StatusPill>
              </span>
              <span className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-400">
                <span className="font-medium" style={{ color: SEVERITY_COLOR[alert.severity] }}>
                  {humanize(alert.severity)}
                </span>
                <span>{humanize(alert.alert_type)}</span>
                {where && (
                  <span className="inline-flex items-center gap-1 min-w-0">
                    <MapPin className="w-3 h-3 shrink-0" aria-hidden="true" />
                    <span className="truncate">{where}</span>
                  </span>
                )}
                <TimeAgo value={alert.created_at} className="ml-auto text-slate-500" />
              </span>
            </button>
          </li>
        );
      })}
    </ul>
  );
}
