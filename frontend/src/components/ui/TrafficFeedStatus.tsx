import { useEffect, useState } from 'react';
import type { TrafficFeedInfo } from '../../api/models';

interface TrafficFeedStatusProps {
  lastUpdated: string | null; // UTC ISO string
  /** Source and polling interval reported by GET /api/v1/health. */
  feed?: TrafficFeedInfo | null;
}

const SOURCE_LABEL: Record<string, { live: string; idle: string }> = {
  simulation: { live: 'Live Simulation', idle: 'Traffic Feed: Simulation' },
  tomtom: { live: 'Live traffic (TomTom)', idle: 'Traffic feed: TomTom' },
};

/** A feed is late after missing more than two polls (never sooner than 60 s). */
export function staleAfterSeconds(feed?: TrafficFeedInfo | null): number {
  return Math.max(60, Math.round((feed?.interval_seconds ?? 15) * 2.5));
}

function formatAge(seconds: number): string {
  if (seconds < 120) return `${seconds}s`;
  if (seconds < 7200) return `${Math.floor(seconds / 60)}m`;
  return `${Math.floor(seconds / 3600)}h`;
}

export function TrafficFeedStatus({ lastUpdated, feed }: TrafficFeedStatusProps) {
  const [now, setNow] = useState(Date.now());
  const labels = SOURCE_LABEL[feed?.source ?? 'simulation'] ?? SOURCE_LABEL.simulation;

  useEffect(() => {
    // Update the 'now' state every second so the "8s ago" text updates continuously
    const interval = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(interval);
  }, []);

  if (!lastUpdated) {
    return (
      <div className="flex flex-col items-end hidden sm:flex" aria-live="polite">
        <div className="flex items-center gap-1.5 text-slate-400 text-xs font-semibold">
          <span className="w-2 h-2 rounded-full bg-slate-500"></span>
          {labels.idle}
        </div>
        <div className="text-xs text-slate-500">Waiting for data...</div>
      </div>
    );
  }

  const lastUpdatedTime = new Date(lastUpdated).getTime();
  const diffSeconds = Math.max(0, Math.floor((now - lastUpdatedTime) / 1000));
  const isStale = diffSeconds > staleAfterSeconds(feed);

  const statusColor = isStale ? 'bg-yellow-500' : 'bg-green-500';
  const textColor = isStale ? 'text-yellow-400' : 'text-green-400';
  const label = isStale ? 'Traffic feed delayed' : labels.live;

  return (
    <div className="flex flex-col items-end hidden sm:flex" aria-live="polite">
      <div className={`flex items-center gap-1.5 ${textColor} text-xs font-semibold transition-colors duration-500`}>
        <span className={`w-2 h-2 rounded-full ${statusColor} ${!isStale && 'animate-pulse'}`}></span>
        {label}
      </div>
      <div className="text-xs text-slate-400 transition-colors duration-500">
        Updated {formatAge(diffSeconds)} ago
      </div>
    </div>
  );
}
