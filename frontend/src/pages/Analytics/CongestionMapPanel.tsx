import { useCongestionHeatmap } from '../../api/queries';
import { BaseMap } from '../../components/ui/Map/BaseMap';
import { Spinner } from '../../components/ui/Spinner';
import { ErrorState } from '../../components/ui/ErrorState';
import { MapPin } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

export function CongestionMapPanel() {
  const { data: heatmapData, isLoading, isError, refetch } = useCongestionHeatmap();
  const navigate = useNavigate();

  if (isLoading) {
    return (
      <div className="flex h-96 items-center justify-center">
        <Spinner size={32} />
      </div>
    );
  }

  if (isError || !heatmapData) {
    return (
      <div className="h-96">
        <ErrorState message="Failed to load congestion heatmap" onRetry={refetch} />
      </div>
    );
  }

  const handleSegmentSelect = (segmentId: string | null) => {
    if (segmentId) {
      navigate(`/traffic?segment=${segmentId}`);
    }
  };

  return (
    <div className="h-[600px] flex flex-col bg-slate-900 border border-slate-800 rounded-xl overflow-hidden">
      <div className="p-4 border-b border-slate-800 bg-slate-950 flex justify-between items-center">
        <div>
          <h2 className="font-semibold text-slate-100 flex items-center gap-2">
            <MapPin className="w-5 h-5 text-blue-400" />
            Current Congestion Snapshot
          </h2>
          <p className="text-xs text-slate-400 mt-1">Real-time view of network traffic</p>
        </div>
      </div>
      
      <div className="flex-1 relative">
        <BaseMap 
          heatmapData={heatmapData}
          onSegmentSelect={handleSegmentSelect}
          selectedSegmentId={null}
        />
        
        {/* Map Legend Overlay */}
        <div className="absolute bottom-6 right-6 bg-slate-900/90 backdrop-blur-sm border border-slate-700 p-3 rounded-lg shadow-xl pointer-events-none">
          <h4 className="text-xs font-semibold text-slate-300 mb-2">Congestion Level</h4>
          <div className="space-y-1.5">
            <div className="flex items-center gap-2">
              <div className="w-3 h-3 rounded-full bg-green-500"></div>
              <span className="text-xs text-slate-400">Free Flow</span>
            </div>
            <div className="flex items-center gap-2">
              <div className="w-3 h-3 rounded-full bg-blue-500"></div>
              <span className="text-xs text-slate-400">Light</span>
            </div>
            <div className="flex items-center gap-2">
              <div className="w-3 h-3 rounded-full bg-yellow-500"></div>
              <span className="text-xs text-slate-400">Moderate</span>
            </div>
            <div className="flex items-center gap-2">
              <div className="w-3 h-3 rounded-full bg-orange-500"></div>
              <span className="text-xs text-slate-400">Heavy</span>
            </div>
            <div className="flex items-center gap-2">
              <div className="w-3 h-3 rounded-full bg-red-500"></div>
              <span className="text-xs text-slate-400">Standstill</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
