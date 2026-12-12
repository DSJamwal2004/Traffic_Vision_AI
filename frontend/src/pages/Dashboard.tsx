import { useMemo, useState } from 'react';
import { KPISummary } from './Dashboard/KPISummary';
import { TrafficMap } from './Dashboard/TrafficMap';
import { CurrentTrafficPanel } from './Dashboard/CurrentTrafficPanel';
import { ForecastSummary } from './Dashboard/ForecastSummary';
import { ActiveAlertsPanel } from './Dashboard/ActiveAlertsPanel';
import { InsightsPanel } from './Dashboard/InsightsPanel';
import { useCongestionHeatmap, useSegments } from '../api/queries';
import { busiestSegmentId } from './Dashboard/busiestSegment';

export function Dashboard() {
  const [selectedSegmentId, setSelectedSegmentId] = useState<string | null>(null);

  // We fetch heatmap and segments here to share with CurrentTrafficPanel, 
  // avoiding duplicate network requests if both map and panel need them.
  // TrafficMap also uses these hooks, but React Query caches and deduplicates.
  const { data: heatmapData } = useCongestionHeatmap();
  const { data: segmentsData } = useSegments();

  // Open on the busiest segment instead of three empty "select a segment" panels.
  const defaultSegmentId = useMemo(() => busiestSegmentId(heatmapData, segmentsData), [heatmapData, segmentsData]);
  const activeSegmentId = selectedSegmentId ?? defaultSegmentId;

  return (
    <div className="flex flex-col space-y-6 max-w-7xl mx-auto h-full min-h-0 p-4 md:p-6 lg:p-8">
      
      {/* SUMMARY KPIs */}
      <section>
        <KPISummary />
      </section>

      {/* LARGE TRAFFIC MAP + CURRENT TRAFFIC */}
      <section className="grid grid-cols-1 lg:grid-cols-3 gap-6 lg:h-[400px]">
        <div className="lg:col-span-2 h-[400px] lg:h-full">
          <TrafficMap 
            onSegmentSelect={setSelectedSegmentId} 
            selectedSegmentId={activeSegmentId} 
          />
        </div>
        <div className="h-full">
          <CurrentTrafficPanel 
            segmentId={activeSegmentId} 
            heatmapData={heatmapData}
            segmentsData={segmentsData}
            autoSelected={selectedSegmentId === null && activeSegmentId !== null}
          />
        </div>
      </section>

      {/* FORECAST SUMMARY */}
      <section>
        <ForecastSummary segmentId={activeSegmentId} />
      </section>

      {/* OPERATIONS ROW */}
      <section className="grid grid-cols-1 lg:grid-cols-2 gap-6 pb-8">
        <div className="h-80">
          <ActiveAlertsPanel />
        </div>
        <div className="h-80">
          <InsightsPanel segmentId={activeSegmentId} />
        </div>
      </section>

    </div>
  );
}
