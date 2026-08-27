import { useSegment } from '../../api/queries';
import { Spinner } from '../../components/ui/Spinner';
import { ErrorState } from '../../components/ui/ErrorState';
import { CurrentState } from './SegmentDetail/CurrentState';
import { HistoryChart } from './SegmentDetail/HistoryChart';
import { TrendsPanel } from './SegmentDetail/TrendsPanel';
import { OperationsPanel } from './SegmentDetail/OperationsPanel';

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
      {/* Sticky Header */}
      <div className="sticky top-0 z-10 bg-slate-900/95 backdrop-blur border-b border-slate-800 p-4">
        <h2 className="text-lg font-bold text-slate-100">{segment.name}</h2>
        <div className="text-xs text-slate-400 mt-1 flex gap-4">
          <span>{segment.length_km.toFixed(1)} km</span>
          <span>Max {segment.speed_limit_kmh} km/h</span>
          <span className={`px-1.5 rounded-sm ${segment.status === 'ACTIVE' ? 'bg-green-500/10 text-green-400' : 'bg-slate-700 text-slate-300'}`}>
            {segment.status}
          </span>
        </div>
      </div>

      <div className="p-4 space-y-6">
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
