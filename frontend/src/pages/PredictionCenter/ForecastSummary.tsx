import type { CongestionLevel, PredictionRead } from '../../api/models';
import { Spinner } from '../../components/ui/Spinner';
import { CONGESTION_COLOR, CONGESTION_LABEL } from '../../components/ui/congestion';
import { EmptyState, Stat } from '../../components/ui/primitives';
import { AlertTriangle, Clock, TrendingUp } from 'lucide-react';

interface Props {
  prediction: PredictionRead | null;
  isLoading: boolean;
  isError: boolean;
}

export function ForecastSummary({ prediction, isLoading, isError }: Props) {
  if (isLoading) {
    return (
      <div className="rounded-md border border-slate-800 bg-slate-900 p-6 flex justify-center items-center h-32">
        <Spinner size={28} />
      </div>
    );
  }

  if (isError) {
    return (
      <div role="alert" className="rounded-md border border-red-500/30 p-4 text-center text-sm text-red-300">
        Failed to load existing predictions.
      </div>
    );
  }

  if (!prediction) {
    return (
      <div className="rounded-md border border-dashed border-slate-800">
        <EmptyState icon={TrendingUp} title="No prediction available for the selected horizon." hint="Generate one above; it takes a second." />
      </div>
    );
  }

  if (prediction.status === 'PENDING') {
    return (
      <div className="rounded-md border border-blue-500/30 bg-blue-950/20 p-6 flex flex-col justify-center items-center h-32 gap-3 text-blue-200">
        <Spinner size={22} />
        <span className="text-sm font-medium">Prediction is currently pending...</span>
      </div>
    );
  }

  if (prediction.status === 'FAILED') {
    return (
      <div role="alert" className="rounded-md border border-red-500/30 p-6 flex flex-col justify-center items-center h-32 gap-3 text-red-300">
        <AlertTriangle size={22} aria-hidden="true" />
        <span className="text-sm font-medium">Prediction failed to generate.</span>
      </div>
    );
  }

  const level = prediction.predicted_congestion_level as CongestionLevel | null;
  const agreement = prediction.confidence_score;

  return (
    <section className="rounded-md border border-slate-800 bg-slate-900" aria-label="Forecast">
      <header className="flex flex-wrap items-center justify-between gap-2 px-5 py-4 border-b border-slate-800">
        <h3 className="font-display text-lg font-semibold tracking-wide text-slate-100">Forecasted traffic</h3>
        <span className="inline-flex items-center gap-1.5 text-sm text-slate-400">
          <Clock className="w-4 h-4" aria-hidden="true" />
          For {new Date(prediction.prediction_for).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
        </span>
      </header>

      <div className="grid grid-cols-1 sm:grid-cols-3 divide-y sm:divide-y-0 sm:divide-x divide-slate-800">
        <div className="p-5">
          <p className="text-sm text-slate-400">Congestion</p>
          <p className="mt-1 flex items-center gap-2 font-display text-3xl font-semibold leading-none">
            {level ? (
              <>
                <span className="w-3 h-3 rounded-full" style={{ backgroundColor: CONGESTION_COLOR[level] }} aria-hidden="true" />
                <span style={{ color: CONGESTION_COLOR[level] }}>{CONGESTION_LABEL[level]}</span>
              </>
            ) : (
              <span className="text-slate-400">Not available</span>
            )}
          </p>
        </div>
        <Stat
          className="p-5"
          label="Average speed"
          value={prediction.predicted_avg_speed_kmh != null ? `${prediction.predicted_avg_speed_kmh.toFixed(1)} km/h` : 'Not available'}
        />
        <Stat
          className="p-5"
          label="Vehicles (estimated)"
          value={prediction.predicted_vehicle_count != null ? prediction.predicted_vehicle_count : 'Not available'}
        />
      </div>

      <footer className="px-5 py-4 border-t border-slate-800 space-y-3">
        {agreement != null && (
          <div title="How closely the model's individual trees agree for this input. It is not a calibrated probability.">
            <div className="flex items-center justify-between text-sm">
              <span className="text-slate-300">Model agreement: {(agreement * 100).toFixed(1)}%</span>
            </div>
            <div className="mt-1.5 h-1.5 rounded-full bg-slate-800 overflow-hidden" aria-hidden="true">
              <div className="h-full rounded-full bg-blue-400" style={{ width: `${Math.round(agreement * 100)}%` }} />
            </div>
          </div>
        )}
        <p className="text-xs leading-snug text-slate-500">
          Indicative forecast: the models were trained on freeway data (PeMS08), not on this corridor.
        </p>
      </footer>
    </section>
  );
}
