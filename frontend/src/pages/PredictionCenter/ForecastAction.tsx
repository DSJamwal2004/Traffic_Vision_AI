import { useAuth } from '../../contexts/AuthContext';
import { useForecastMutation } from '../../api/queries';
import type { PredictionRead } from '../../api/models';
import { Zap, Loader2 } from 'lucide-react';

interface Props {
  segmentId: string;
  horizon: number;
  existingPrediction: PredictionRead | null;
}

export function ForecastAction({ segmentId, horizon, existingPrediction }: Props) {
  const { role } = useAuth();
  const mutation = useForecastMutation(segmentId);

  // RBAC check: only ADMIN and TRAFFIC_CONTROLLER can trigger POST /forecast
  if (role === 'PUBLIC_USER') {
    return null; // Entirely hidden for public users
  }

  const handleGenerate = () => {
    mutation.mutate(horizon);
  };

  const isPending = existingPrediction?.status === 'PENDING';
  const isGenerating = mutation.isPending;

  return (
    <div className="flex items-center justify-between border border-blue-900/30 bg-blue-950/10 rounded-lg p-4">
      <div>
        <h4 className="text-sm font-semibold text-slate-200">Generate New Forecast</h4>
        <p className="text-xs text-slate-400 mt-1">Run an ML forecast for the next {horizon} minutes.</p>
      </div>

      <div className="flex items-center gap-4">
        {mutation.isError && (
          <span className="text-xs text-red-400">Request failed. Try again.</span>
        )}
        <button
          onClick={handleGenerate}
          disabled={isGenerating || isPending}
          className="flex items-center gap-2 bg-blue-600 hover:bg-blue-500 disabled:bg-slate-700 disabled:text-slate-400 text-white px-4 py-2 rounded-md text-sm font-medium transition-colors"
        >
          {isGenerating ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" />
              Requesting...
            </>
          ) : (
            <>
              <Zap className="w-4 h-4" />
              Generate Forecast
            </>
          )}
        </button>
      </div>
    </div>
  );
}
