import { Card } from '../../components/ui/Card';
import { Spinner } from '../../components/ui/Spinner';
import { ErrorState } from '../../components/ui/ErrorState';
import { useCongestionHeatmap, useCameras } from '../../api/queries';
import { BaseMap } from '../../components/ui/Map/BaseMap';

interface TrafficMapProps {
  onSegmentSelect: (segmentId: string | null) => void;
  selectedSegmentId: string | null;
}

export function TrafficMap({ onSegmentSelect, selectedSegmentId }: TrafficMapProps) {
  const { data: heatmapData, isLoading: heatmapLoading, isError: heatmapError, refetch: refetchHeatmap } = useCongestionHeatmap();
  const { data: camerasData } = useCameras();

  return (
    <Card className="h-full min-h-[400px] flex flex-col relative overflow-hidden p-0">
      {heatmapLoading && !heatmapData && (
        <div className="absolute inset-0 z-20 flex items-center justify-center bg-slate-900/50 backdrop-blur-sm">
          <Spinner size={32} />
        </div>
      )}
      
      {heatmapError && !heatmapData && (
        <div className="absolute inset-0 z-20 flex items-center justify-center bg-slate-900">
          <ErrorState message="Failed to load traffic heatmap" onRetry={refetchHeatmap} />
        </div>
      )}

      <BaseMap 
        heatmapData={heatmapData}
        camerasData={camerasData}
        selectedSegmentId={selectedSegmentId}
        onSegmentSelect={onSegmentSelect}
      />
    </Card>
  );
}
