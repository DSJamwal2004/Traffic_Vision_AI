import { useSegment } from '../../api/queries';
import { Spinner } from '../../components/ui/Spinner';
import { ErrorState } from '../../components/ui/ErrorState';
import { CurrentState } from './SegmentDetail/CurrentState';
import { HistoryChart } from './SegmentDetail/HistoryChart';
import { TrendsPanel } from './SegmentDetail/TrendsPanel';
import { OperationsPanel } from './SegmentDetail/OperationsPanel';
import { SEGMENT_STATUS_TONE, StatusPill, humanize } from '../../components/ui/primitives';
import { segmentEnds } from '../../api/places';

export function SegmentDetail({ segmentId }: { segmentId: string }) {
  const { data: segment, isLoading, isError, refetch } = useSegment(segmentId);

  if (isLoading) {
    return (
      <div className="h-full flex flex-col items-center justify-center p-4">
        <Spinner size={32} />
      </div>
    );
  }

  if (isError || !segment) {
    return (
      <div className="h-full flex flex-col items-center justify-center p-4">
        <ErrorState message="Failed to load segment details" onRetry={refetch} />
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full bg-slate-900 overflow-y-auto">
      <div className="sticky top-0 z-10 bg-slate-900/95 backdrop-blur border-b border-slate-800 px-5 py-4">
        <div className="flex items-start justify-between gap-3">
          <h2 className="font-display text-2xl font-bold tracking-wide text-slate-50 leading-tight">{segment.name}</h2>
          <StatusPill tone={SEGMENT_STATUS_TONE[segment.status] ?? 'grey'} className="shrink-0 mt-1">{humanize(segment.status)}</StatusPill>
        </div>
        <p className="mt-1 text-sm text-slate-400">
          {segmentEnds(segment.start_point, segment.end_point)}
        </p>
        <p className="mt-1 text-sm text-slate-400 flex flex-wrap gap-x-4">
          <span>{segment.length_km.toFixed(1)} km</span>
          <span>Max {segment.speed_limit_kmh} km/h</span>
          {segment.free_flow_speed_kmh ? <span>Usually {Math.round(segment.free_flow_speed_kmh)} km/h</span> : null}
        </p>
      </div>

      <div className="p-5 space-y-7">
        <section>
          <CurrentState segmentId={segmentId} />
        </section>

        <section>
          <HistoryChart segmentId={segmentId} />
        </section>

        <section>
          <TrendsPanel segmentId={segmentId} />
        </section>

        <section>
          <OperationsPanel segmentId={segmentId} />
        </section>
      </div>
    </div>
  );
}
