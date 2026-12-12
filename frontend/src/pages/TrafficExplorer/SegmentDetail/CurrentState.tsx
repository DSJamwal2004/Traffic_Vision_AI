import { useLatestReading, useSegment } from '../../../api/queries';
import { Spinner } from '../../../components/ui/Spinner';
import { CONGESTION_COLOR, CONGESTION_LABEL } from '../../../components/ui/congestion';
import { SectionHeading, TimeAgo } from '../../../components/ui/primitives';
import type { CongestionLevel } from '../../../api/models';

export function CurrentState({ segmentId }: { segmentId: string }) {
  const { data: reading, isLoading, isError } = useLatestReading(segmentId);
  const { data: segment } = useSegment(segmentId);

  if (isLoading) {
    return (
      <div className="rounded-md border border-slate-800 p-4 flex justify-center">
        <Spinner size={24} />
      </div>
    );
  }

  if (isError || !reading) {
    return (
      <div className="rounded-md border border-dashed border-slate-800 p-4 text-center text-sm text-slate-400">
        Current reading unavailable.
      </div>
    );
  }

  const level = reading.congestion_level as CongestionLevel;
  // "Usual" speed: measured free flow from the live feed, else the posted limit.
  const usual = segment ? segment.free_flow_speed_kmh || segment.speed_limit_kmh : null;
  const share = usual ? Math.round((reading.average_speed_kmh / usual) * 100) : null;

  return (
    <div>
      <SectionHeading action={<span className="text-xs text-slate-500">Updated <TimeAgo value={reading.recorded_at} /></span>}>
        Right now
      </SectionHeading>
      <div className="rounded-md border border-slate-800 bg-slate-950/40 p-4">
        <div className="flex items-end justify-between gap-4">
          <p className="font-display text-5xl font-semibold leading-none tabular-nums text-slate-50">
            {reading.average_speed_kmh.toFixed(1)}
            <span className="ml-1 text-lg font-medium text-slate-400">km/h</span>
          </p>
          <p className="flex items-center gap-2 text-[15px] font-semibold" style={{ color: CONGESTION_COLOR[level] }}>
            <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: CONGESTION_COLOR[level] }} aria-hidden="true" />
            {CONGESTION_LABEL[level] ?? level}
          </p>
        </div>
        {share !== null && usual !== null && (
          <>
            <div className="mt-4 h-1.5 rounded-full bg-slate-800 overflow-hidden" aria-hidden="true">
              <div className="h-full rounded-full" style={{ width: `${Math.min(100, share)}%`, backgroundColor: CONGESTION_COLOR[level] }} />
            </div>
            <p className="mt-2 text-sm text-slate-400">
              {share}% of its usual {Math.round(usual)} km/h
              {segment?.free_flow_speed_kmh ? ' (measured free flow)' : ' (speed limit)'}
            </p>
          </>
        )}
        <p className="mt-3 text-sm text-slate-400">
          <span className="font-medium text-slate-200 tabular-nums">{reading.vehicle_count}</span> vehicles in the last reading
        </p>
      </div>
    </div>
  );
}
