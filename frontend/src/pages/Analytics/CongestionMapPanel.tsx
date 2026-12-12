import { useCongestionHeatmap } from '../../api/queries';
import { BaseMap } from '../../components/ui/Map/BaseMap';
import { Skeleton } from '../../components/ui/Skeleton';
import { ErrorState } from '../../components/ui/ErrorState';
import { Card, CardHeader, CardTitle } from '../../components/ui/Card';
import { useNavigate } from 'react-router-dom';

export function CongestionMapPanel() {
  const { data: heatmapData, isLoading, isError, refetch } = useCongestionHeatmap();
  const navigate = useNavigate();

  if (isLoading) {
    return <Skeleton className="h-[600px] w-full rounded-md" />;
  }

  if (isError || !heatmapData) {
    return (
      <div className="h-96">
        <ErrorState message="The congestion map could not be loaded." onRetry={refetch} />
      </div>
    );
  }

  const handleSegmentSelect = (segmentId: string | null) => {
    if (segmentId) {
      navigate(`/traffic?segment=${segmentId}`);
    }
  };

  return (
    <Card className="h-[600px] flex flex-col overflow-hidden">
      <CardHeader>
        <CardTitle>Congestion on the map</CardTitle>
        <span className="text-sm text-slate-400">Select a segment to open it in Traffic Explorer</span>
      </CardHeader>
      {/* The map draws its own legend in the shared congestion colours. */}
      <div className="flex-1 relative">
        <BaseMap heatmapData={heatmapData} onSegmentSelect={handleSegmentSelect} selectedSegmentId={null} />
      </div>
    </Card>
  );
}
