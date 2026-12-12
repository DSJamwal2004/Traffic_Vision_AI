import { useState } from 'react';
import { useAlert, useResolveAlert, useDismissAlert, useDeleteAlert, useSegment } from '../../api/queries';
import { useAuth } from '../../contexts/AuthContext';
import { Spinner } from '../../components/ui/Spinner';
import { ConfirmDialog } from '../../components/ui/ConfirmDialog';
import { BaseMap } from '../../components/ui/Map/BaseMap';
import { MapPin, ExternalLink, CheckCircle, XCircle, Trash2 } from 'lucide-react';
import { ALERT_STATUS_TONE, Button, FactGrid, SEVERITY_COLOR, SectionHeading, StatusPill, TimeAgo, humanize } from '../../components/ui/primitives';
import { Link, useNavigate } from 'react-router-dom';
import { segmentEnds } from '../../api/places';

interface Props {
  alertId: string;
}

export function AlertDetail({ alertId }: Props) {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [showConfirmDelete, setShowConfirmDelete] = useState(false);
  
  const { data: alert, isLoading, isError, refetch } = useAlert(alertId);
  const { data: segment } = useSegment(alert?.segment_id || null);
  
  const { mutate: resolveAlert, isPending: isResolving } = useResolveAlert();
  const { mutate: dismissAlert, isPending: isDismissing } = useDismissAlert();
  const { mutate: deleteAlert, isPending: isDeleting } = useDeleteAlert();

  if (isLoading) {
    return (
      <div className="flex h-full items-center justify-center bg-slate-900 border border-slate-800 rounded-lg">
        <Spinner size={32} />
      </div>
    );
  }

  if (isError || !alert) {
    return (
      <div className="flex flex-col h-full items-center justify-center bg-slate-900 border border-slate-800 rounded-lg text-slate-400 p-6 text-center">
        <p className="text-base font-semibold text-slate-300 mb-2">Alert not found or unavailable.</p>
        <p className="text-xs text-slate-500 mb-4 max-w-xs">The requested alert ID may be invalid, deleted, or inaccessible.</p>
        <div className="flex items-center gap-3">
          <button 
            onClick={() => refetch()}
            className="btn btn-sm btn-secondary"
          >
            Retry
          </button>
          <button 
            onClick={() => navigate('/alerts')}
            className="btn btn-sm btn-secondary"
          >
            View All Alerts
          </button>
        </div>
      </div>
    );
  }

  const isControllerOrAdmin = user?.role === 'ADMIN' || user?.role === 'TRAFFIC_CONTROLLER';
  const isAdmin = user?.role === 'ADMIN';
  const isActive = alert.status === 'ACTIVE';

  const handleDelete = () => {
    deleteAlert(alert.id, {
      onSuccess: () => {
        setShowConfirmDelete(false);
        navigate('/alerts');
      }
    });
  };

  // Map Data for BaseMap
  const mapData = segment ? [{
    segment_id: segment.id,
    // Alert severity (HIGH/CRITICAL) is not a congestion level; map it to the
    // congestion level that triggers that severity so the segment is coloured.
    congestion_level:
      alert.alert_type === 'CONGESTION'
        ? (alert.severity === 'CRITICAL' ? 'STANDSTILL' : alert.severity === 'HIGH' ? 'HEAVY' : 'MODERATE')
        : 'UNKNOWN',
    vehicle_count: 0,
    average_speed_kmh: segment.speed_limit_kmh,
    recorded_at: alert.created_at,
    start_latitude: segment.start_latitude,
    start_longitude: segment.start_longitude,
    end_latitude: segment.end_latitude,
    end_longitude: segment.end_longitude
  } as any] : [];

  const facts = [
    { label: 'Status', value: <StatusPill tone={ALERT_STATUS_TONE[alert.status] ?? 'grey'}>{humanize(alert.status)}</StatusPill> },
    { label: 'Severity', value: <span style={{ color: SEVERITY_COLOR[alert.severity] }}>{humanize(alert.severity)}</span> },
    { label: 'Type', value: humanize(alert.alert_type) },
    { label: 'Raised', value: <><TimeAgo value={alert.created_at} /> <span className="text-slate-500 font-normal">({new Date(alert.created_at).toLocaleString()})</span></> },
    alert.resolved_at
      ? { label: 'Resolved', value: new Date(alert.resolved_at).toLocaleString() }
      : { label: 'Last update', value: new Date(alert.updated_at ?? alert.created_at).toLocaleString() },
    { label: 'Raised by', value: alert.created_by ? 'Operator report' : 'Automatic detection' },
  ];

  return (
    <article className="h-full flex flex-col bg-slate-900 border border-slate-800 rounded-md overflow-hidden">
      <div aria-hidden="true" className="h-1 shrink-0" style={{ backgroundColor: SEVERITY_COLOR[alert.severity] ?? '#80888f' }} />

      <header className="px-6 pt-5 pb-4 border-b border-slate-800 flex flex-col lg:flex-row lg:items-start justify-between gap-4">
        <div className="min-w-0">
          <p className="text-sm text-slate-400">{humanize(alert.alert_type)} alert</p>
          <h2 className="mt-1 font-display text-2xl font-bold tracking-wide text-slate-50 leading-tight">{alert.title}</h2>
        </div>
        <div className="flex flex-wrap gap-2 shrink-0">
          {isControllerOrAdmin && isActive && (
            <>
              <Button variant="success" size="sm" icon={CheckCircle} loading={isResolving} disabled={isDismissing} onClick={() => resolveAlert(alert.id)}>
                Resolve
              </Button>
              <Button variant="secondary" size="sm" icon={XCircle} loading={isDismissing} disabled={isResolving} onClick={() => dismissAlert(alert.id)}>
                Dismiss
              </Button>
            </>
          )}
          {isAdmin && (
            <Button variant="danger" size="sm" icon={Trash2} loading={isDeleting} onClick={() => setShowConfirmDelete(true)}>
              Delete
            </Button>
          )}
        </div>
      </header>

      <div className="flex-1 overflow-y-auto px-6 py-5 space-y-7">
        <FactGrid items={facts} />

        <section>
          <SectionHeading>What happened</SectionHeading>
          <p className="text-[15px] text-slate-300 leading-relaxed whitespace-pre-wrap max-w-prose">
            {alert.description || 'No description was given.'}
          </p>
        </section>

        <section>
          <SectionHeading
            action={segment && (
              <Link
                to={`/traffic?segment=${segment.id}`}
                className="inline-flex items-center gap-1.5 text-sm font-medium text-blue-300 hover:text-blue-200"
              >
                Open in Traffic Explorer <ExternalLink className="w-3.5 h-3.5" aria-hidden="true" />
              </Link>
            )}
          >
            Where
          </SectionHeading>
          {segment ? (
            <>
              <p className="flex items-center gap-2 text-[15px] text-slate-200">
                <MapPin className="w-4 h-4 text-blue-300" aria-hidden="true" />
                <span className="font-medium">{segment.name}</span>
                <span className="text-slate-500">{segmentEnds(segment.start_point, segment.end_point)}</span>
              </p>
              <div className="mt-3 h-64 rounded-md border border-slate-800 overflow-hidden relative">
                <BaseMap heatmapData={mapData} selectedSegmentId={segment.id} onSegmentSelect={() => {}} />
              </div>
            </>
          ) : (
            <p className="text-sm text-slate-500">{alert.segment_id ? 'Loading the road segment…' : 'This alert is not tied to a road segment.'}</p>
          )}
        </section>
      </div>

      <ConfirmDialog 
        isOpen={showConfirmDelete}
        title="Delete alert"
        message={`Are you sure you want to permanently delete "${alert.title}"? This action cannot be undone.`}
        confirmText="Delete alert"
        onConfirm={handleDelete}
        onCancel={() => setShowConfirmDelete(false)}
        isLoading={isDeleting}
      />
    </article>
  );
}
