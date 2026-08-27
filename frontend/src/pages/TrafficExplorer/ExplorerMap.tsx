import { BaseMap } from '../../components/ui/Map/BaseMap';
import { useCongestionHeatmap, useCameras } from '../../api/queries';
import { Spinner } from '../../components/ui/Spinner';
import { ErrorState } from '../../components/ui/ErrorState';

interface ExplorerMapProps {
  selectedSegmentId: string | null;
  onSegmentSelect: (id: string | null) => void;
}

export function ExplorerMap({ selectedSegmentId, onSegmentSelect }: ExplorerMapProps) {
  const { data: heatmapData, isLoading, isError, refetch } = useCongestionHeatmap();
  const { data: camerasData } = useCameras();

  return (
    <div className="h-full w-full relative border border-slate-800 rounded-lg overflow-hidden">
      {isLoading && !heatmapData && (
        <div className="absolute inset-0 z-20 flex items-center justify-center bg-slate-900/50 backdrop-blur-sm">
          <Spinner size={32} />
        </div>
      )}
      
      {isError && !heatmapData && (
        <div className="absolute inset-0 z-20 flex items-center justify-center bg-slate-900">
          <ErrorState message="Failed to load traffic heatmap" onRetry={refetch} />
        </div>
      )}

      <BaseMap
        heatmapData={heatmapData}
        camerasData={camerasData}
        selectedSegmentId={selectedSegmentId}
        onSegmentSelect={onSegmentSelect}
      />
    </div>
  );
}
