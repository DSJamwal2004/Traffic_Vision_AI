import { useEffect, useState } from 'react';

interface TrafficFeedStatusProps {
  lastUpdated: string | null; // UTC ISO string
}

export function TrafficFeedStatus({ lastUpdated }: TrafficFeedStatusProps) {
  const [now, setNow] = useState(Date.now());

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
          Traffic Feed: Simulation
        </div>
        <div className="text-[10px] text-slate-500">Waiting for data...</div>
      </div>
    );
  }

  const lastUpdatedTime = new Date(lastUpdated).getTime();
  const diffSeconds = Math.floor((now - lastUpdatedTime) / 1000);
  
  // 60-second threshold for staleness
  const isStale = diffSeconds > 60;
  
  const statusColor = isStale ? 'bg-yellow-500' : 'bg-green-500';
  const textColor = isStale ? 'text-yellow-400' : 'text-green-400';
  const label = isStale ? 'Traffic feed delayed' : 'Live Simulation';

  return (
    <div className="flex flex-col items-end hidden sm:flex" aria-live="polite">
      <div className={`flex items-center gap-1.5 ${textColor} text-xs font-semibold transition-colors duration-500`}>
        <span className={`w-2 h-2 rounded-full ${statusColor} ${!isStale && 'animate-pulse'}`}></span>
        {label}
      </div>
      <div className="text-[10px] text-slate-400 transition-colors duration-500">
        Updated {diffSeconds >= 0 ? diffSeconds : 0}s ago
      </div>
    </div>
  );
}
