import type { PredictionRead } from '../../api/models';
import { Spinner } from '../../components/ui/Spinner';
import { Clock, Activity, Car, CheckCircle, AlertTriangle } from 'lucide-react';

interface Props {
  prediction: PredictionRead | null;
  isLoading: boolean;
  isError: boolean;
}

export function ForecastSummary({ prediction, isLoading, isError }: Props) {
  if (isLoading) {
    return (
      <div className="border border-slate-800 bg-slate-900 rounded-lg p-6 flex justify-center items-center h-32">
        <Spinner size={32} />
      </div>
    );
  }

  if (isError) {
    return (
      <div className="border border-red-900/50 bg-red-950/20 text-red-400 rounded-lg p-4 text-center text-sm">
        Failed to load existing predictions.
      </div>
    );
  }

  if (!prediction) {
    return (
      <div className="border border-slate-800 bg-slate-900/50 rounded-lg p-6 text-center text-sm text-slate-500">
        No prediction available for the selected horizon.
      </div>
    );
  }

  if (prediction.status === 'PENDING') {
    return (
      <div className="border border-blue-900/50 bg-blue-950/20 rounded-lg p-6 flex flex-col justify-center items-center h-32 gap-3 text-blue-400">
        <Spinner size={24} />
        <span className="text-sm font-medium">Prediction is currently pending...</span>
      </div>
    );
  }

  if (prediction.status === 'FAILED') {
    return (
      <div className="border border-red-900/50 bg-red-950/20 rounded-lg p-6 flex flex-col justify-center items-center h-32 gap-3 text-red-400">
        <AlertTriangle size={24} />
        <span className="text-sm font-medium">Prediction failed to generate.</span>
      </div>
    );
  }

  const getCongestionColor = (level: string | null) => {
    switch (level) {
      case 'FREE_FLOW':
      case 'LIGHT': return 'text-green-400';
      case 'MODERATE': return 'text-yellow-400';
      case 'HEAVY': return 'text-orange-400';
      case 'STANDSTILL': return 'text-red-400';
      default: return 'text-slate-400';
    }
  };

  return (
    <div className="border border-slate-800 bg-slate-900 rounded-lg p-6">
      <div className="flex justify-between items-center mb-6">
        <h3 className="text-lg font-semibold text-slate-200">Forecasted Traffic State</h3>
        <div className="flex items-center gap-2 text-sm text-slate-400">
          <Clock className="w-4 h-4" />
          <span>For {new Date(prediction.prediction_for).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* Congestion */}
        <div className="bg-slate-950 border border-slate-800 rounded p-4 flex flex-col">
          <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2 flex items-center gap-2">
            <Activity className="w-4 h-4" /> Predicted Congestion
          </span>
          <span className={`text-xl font-bold mt-auto ${getCongestionColor(prediction.predicted_congestion_level)}`}>
            {prediction.predicted_congestion_level ? prediction.predicted_congestion_level.replace('_', ' ') : 'N/A'}
          </span>
        </div>

        {/* Speed */}
        <div className="bg-slate-950 border border-slate-800 rounded p-4 flex flex-col">
          <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2 flex items-center gap-2">
            Predicted Speed
          </span>
          <span className="text-xl font-bold mt-auto text-slate-200">
            {prediction.predicted_avg_speed_kmh != null ? `${prediction.predicted_avg_speed_kmh.toFixed(1)} km/h` : 'N/A'}
          </span>
        </div>

        {/* Volume */}
        <div className="bg-slate-950 border border-slate-800 rounded p-4 flex flex-col">
          <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2 flex items-center gap-2">
            <Car className="w-4 h-4" /> Predicted Volume
          </span>
          <span className="text-xl font-bold mt-auto text-slate-200">
            {prediction.predicted_vehicle_count != null ? prediction.predicted_vehicle_count : 'N/A'}
          </span>
        </div>
      </div>
      
      {prediction.confidence_score != null && (
        <div className="mt-4 flex items-center justify-end text-xs text-slate-400 gap-1">
          <CheckCircle className="w-3 h-3 text-emerald-500" />
          <span>Prediction confidence: {(prediction.confidence_score * 100).toFixed(1)}%</span>
        </div>
      )}
    </div>
  );
}
