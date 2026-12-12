import { useAuth } from '../../contexts/AuthContext';
import { useForecastMutation } from '../../api/queries';
import type { PredictionRead } from '../../api/models';
import { Zap, Loader2 } from 'lucide-react';
import { errorMessage } from '../../api/errors';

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
    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-md border border-slate-800 bg-slate-900 px-5 py-4">
      <div>
        <p className="text-[15px] font-semibold text-slate-100">Forecast the next {horizon} minutes</p>
        <p className="text-sm text-slate-400 mt-0.5">Uses the last hour of readings on this segment.</p>
      </div>

      <div className="flex flex-col sm:items-end gap-2">
        <button
          type="button"
          onClick={handleGenerate}
          disabled={isGenerating || isPending}
          className="btn btn-primary"
        >
          {isGenerating ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />
              Requesting...
            </>
          ) : (
            <>
              <Zap className="w-4 h-4" aria-hidden="true" />
              Generate forecast
            </>
          )}
        </button>
        {mutation.isError && (
          // 422 explains what is missing (e.g. no readings in the last 15 minutes); retrying won't help.
          <span className="text-sm text-red-300 max-w-sm sm:text-right" role="alert">
            {errorMessage(mutation.error, 'Request failed. Try again.')}
          </span>
        )}
      </div>
    </div>
  );
}
