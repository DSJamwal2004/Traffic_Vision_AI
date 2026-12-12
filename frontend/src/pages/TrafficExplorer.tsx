import { useState } from 'react';
import { SegmentList } from './TrafficExplorer/SegmentList';
import { ExplorerMap } from './TrafficExplorer/ExplorerMap';
import { SegmentDetail } from './TrafficExplorer/SegmentDetail';

export function TrafficExplorer() {
  const [selectedSegmentId, setSelectedSegmentId] = useState<string | null>(null);

  return (
    <div className="flex flex-col lg:h-full lg:overflow-hidden p-4 md:p-6">
      <div className="flex-none pb-4 border-b border-slate-800">
        <h2 className="sr-only">Traffic Explorer</h2>
        <p className="text-sm text-slate-400">Discover and analyze traffic segment data in real-time.</p>
      </div>

      <div className="flex-1 flex flex-col lg:flex-row mt-4 gap-6 lg:min-h-0 lg:overflow-hidden">
        {/* Left Panel: Segment List */}
        <div className="w-full lg:w-80 flex-none h-64 lg:h-full overflow-hidden bg-slate-900 border border-slate-800 rounded-lg flex flex-col">
          <SegmentList 
            selectedSegmentId={selectedSegmentId} 
            onSegmentSelect={setSelectedSegmentId} 
          />
        </div>

        {/* Middle Panel: Map */}
        <div className="w-full lg:flex-1 h-[400px] lg:h-full min-h-0">
          <ExplorerMap 
            selectedSegmentId={selectedSegmentId} 
            onSegmentSelect={setSelectedSegmentId} 
          />
        </div>

        {/* Right Panel: Detail (Only shown if selected) */}
        {selectedSegmentId && (
          <div className="w-full lg:w-96 flex-none h-[600px] lg:h-full overflow-y-auto bg-slate-900 border border-slate-800 rounded-lg flex flex-col">
            <SegmentDetail segmentId={selectedSegmentId} />
          </div>
        )}
      </div>
    </div>
  );
}
