import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Badge } from '../../components/ui/Badge';
import { Skeleton } from '../../components/ui/Skeleton';
import { ErrorState } from '../../components/ui/ErrorState';
import { useUpcomingPredictions } from '../../api/queries';
import { TrendingUp, Clock } from 'lucide-react';

interface ForecastSummaryProps {
  segmentId: string | null;
}

export function ForecastSummary({ segmentId }: ForecastSummaryProps) {
  const { data, isLoading, isError, refetch } = useUpcomingPredictions(segmentId);

  if (!segmentId) {
    return (
      <Card className="h-full flex items-center justify-center text-slate-500 p-6 text-center">
        Select a segment to view predictions
      </Card>
    );
  }

  if (isLoading) {
    return (
      <Card className="h-full">
        <CardHeader>
          <CardTitle className="flex items-center gap-2"><TrendingUp className="w-4 h-4"/> Forecast</CardTitle>
        </CardHeader>
        <CardContent className="grid grid-cols-3 gap-4">
          {[1, 2, 3].map(i => (
            <div key={i} className="space-y-2">
              <Skeleton className="h-4 w-16" />
              <Skeleton className="h-10 w-full" />
            </div>
          ))}
        </CardContent>
      </Card>
    );
  }

  if (isError) {
    return (
      <Card className="h-full border-red-500/20">
        <ErrorState message="Failed to load predictions" onRetry={refetch} />
      </Card>
    );
  }

  // Filter to just the primary horizons if possible, or take what we have and sort by horizon
  const predictions = (data || []).sort((a, b) => a.horizon_minutes - b.horizon_minutes).slice(0, 3);

  if (predictions.length === 0) {
    return (
      <Card className="h-full flex items-center justify-center text-slate-500 p-6 text-center">
        No forecast available for this segment
      </Card>
    );
  }

  const getBadgeVariant = (level: string | null) => {
    if (!level) return 'default';
    switch (level) {
      case 'FREE_FLOW':
      case 'LIGHT': return 'success';
      case 'MODERATE': return 'warning';
      case 'HEAVY': 
      case 'STANDSTILL': return 'error';
      default: return 'default';
    }
  };

  return (
    <Card className="h-full">
      <CardHeader>
        <CardTitle className="flex items-center justify-between w-full">
          <div className="flex items-center gap-2">
            <TrendingUp className="w-4 h-4 text-indigo-400" />
            Forecast
          </div>
          {predictions[0]?.model_version && (
            <span className="text-[10px] text-slate-500 font-mono bg-slate-800 px-1.5 py-0.5 rounded">
              {predictions[0].model_version}
            </span>
          )}
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          {predictions.map((pred) => (
            <div key={pred.id} className="bg-slate-800/30 border border-slate-700/50 rounded-lg p-3">
              <div className="flex items-center gap-1.5 text-slate-300 text-sm font-medium mb-3 border-b border-slate-700/50 pb-2">
                <Clock className="w-3.5 h-3.5 text-slate-400" />
                +{pred.horizon_minutes} min
              </div>
              
              <div className="space-y-3">
                <div>
                  <div className="text-xs text-slate-500 mb-1">Congestion</div>
                  {pred.predicted_congestion_level ? (
                    <Badge variant={getBadgeVariant(pred.predicted_congestion_level)}>
                      {pred.predicted_congestion_level.replace('_', ' ')}
                    </Badge>
                  ) : (
                    <span className="text-sm text-slate-400">Unavailable</span>
                  )}
                </div>
                
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <div className="text-[10px] uppercase text-slate-500 tracking-wider mb-0.5">Speed</div>
                    <div className="text-sm font-semibold text-slate-200">
                      {pred.predicted_avg_speed_kmh !== null ? `${pred.predicted_avg_speed_kmh.toFixed(0)} km/h` : 'N/A'}
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] uppercase text-slate-500 tracking-wider mb-0.5">Volume</div>
                    <div className="text-sm font-semibold text-slate-200">
                      {pred.predicted_vehicle_count !== null ? pred.predicted_vehicle_count : 'N/A'}
                    </div>
                  </div>
                </div>

                {pred.confidence_score !== null && (
                  <div className="w-full bg-slate-800 rounded-full h-1 mt-2 flex overflow-hidden" title={`Confidence: ${(pred.confidence_score * 100).toFixed(0)}%`}>
                    <div 
                      className="bg-indigo-500 h-1" 
                      style={{ width: `${pred.confidence_score * 100}%` }}
                    />
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}
