import type { PredictionRead } from './models';

function requestedTime(p: PredictionRead): number {
  return Date.parse(p.requested_at || p.created_at) || 0;
}

/**
 * The most recently requested prediction for each horizon, sorted by horizon.
 *
 * The upcoming endpoint returns every prediction whose target time is still in
 * the future, oldest target first. Picking the first match per horizon showed
 * an older forecast (computed before newer readings or the measured free-flow
 * speed were known) instead of the one just generated.
 */
export function latestPerHorizon(predictions: readonly PredictionRead[] | undefined): PredictionRead[] {
  const byHorizon = new Map<number, PredictionRead>();
  for (const p of predictions ?? []) {
    const current = byHorizon.get(p.horizon_minutes);
    if (!current || requestedTime(p) > requestedTime(current)) {
      byHorizon.set(p.horizon_minutes, p);
    }
  }
  return [...byHorizon.values()].sort((a, b) => a.horizon_minutes - b.horizon_minutes);
}
