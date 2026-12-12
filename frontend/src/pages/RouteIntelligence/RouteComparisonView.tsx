import { useRouteComparison } from '../../api/queries';
import { Spinner } from '../../components/ui/Spinner';
import { Button } from '../../components/ui/primitives';
import { CONGESTION_COLOR, CONGESTION_LABEL } from '../../components/ui/congestion';
import type { CongestionLevel } from '../../api/models';
import { AlertTriangle, ArrowRight } from 'lucide-react';

interface Props {
  routeIds: string[];
  onSelectRecommended: (id: string) => void;
}

/** Matches the backend bound on GET /routes/compare (AUDIT-022). */
export const MAX_COMPARE_ROUTES = 10;

const formatMinutes = (mins: number) => {
  if (mins < 60) return `${Math.round(mins)} min`;
  const h = Math.floor(mins / 60);
  const m = Math.round(mins % 60);
  return `${h}h ${m}m`;
};

const panel = 'rounded-md border border-slate-700 bg-slate-900/95 backdrop-blur-md shadow-2xl';

export function RouteComparisonView({ routeIds, onSelectRecommended }: Props) {
  const compared = routeIds.slice(0, MAX_COMPARE_ROUTES);
  const truncated = routeIds.length > MAX_COMPARE_ROUTES;
  const { data: comparison, isLoading, isError } = useRouteComparison(compared);

  if (routeIds.length < 2) {
    return <div className={`${panel} p-4 text-center text-sm text-slate-300`}>Select at least 2 routes to compare.</div>;
  }

  if (isLoading) {
    return (
      <div className={`${panel} p-6 flex items-center justify-center gap-3`}>
        <Spinner size={22} />
        <span className="text-sm text-slate-300">Comparing routes…</span>
      </div>
    );
  }

  if (isError || !comparison) {
    return (
      <div role="alert" className={`${panel} p-4 flex gap-2 items-center text-sm text-red-300`}>
        <AlertTriangle className="w-4 h-4" aria-hidden="true" /> The routes could not be compared.
      </div>
    );
  }

  const recommendedRoute = comparison.routes.find((r) => r.route_id === comparison.recommended_route_id);
  const slowest = Math.max(1, ...comparison.routes.map((r) => r.estimated_travel_minutes));
  const ranked = [...comparison.routes].sort((a, b) => a.rank - b.rank);

  return (
    <div className={`${panel} p-4 grid gap-4 lg:grid-cols-[280px_1fr]`}>
      <section className="rounded-md border border-blue-500/40 bg-blue-950/30 p-4 flex flex-col">
        <h3 className="text-sm font-medium text-blue-200">Recommended Route</h3>
        {recommendedRoute ? (
          <>
            <p className="mt-1 font-display text-xl font-bold tracking-wide text-slate-50">{recommendedRoute.route_name}</p>
            <p className="font-display text-4xl font-semibold leading-tight tabular-nums text-blue-200">
              {formatMinutes(recommendedRoute.estimated_travel_minutes)}
            </p>
            <p className="mt-2 text-sm text-slate-300 leading-snug">{recommendedRoute.recommendation_reason}</p>
            <Button variant="primary" className="mt-4 w-full" onClick={() => onSelectRecommended(recommendedRoute.route_id)}>
              Select Route <ArrowRight className="w-4 h-4" aria-hidden="true" />
            </Button>
          </>
        ) : (
          <p className="mt-2 text-sm text-slate-400">No recommendation available.</p>
        )}
      </section>

      <section aria-label="Travel time by route">
        {truncated && (
          <p className="mb-2 text-xs text-amber-300">
            Comparing the first {MAX_COMPARE_ROUTES} of {routeIds.length} routes (the comparison is limited to {MAX_COMPARE_ROUTES}).
          </p>
        )}
        <ol className="space-y-3">
          {ranked.map((r) => {
            const isRecommended = r.route_id === comparison.recommended_route_id;
            const worst = r.worst_congestion_level as CongestionLevel | null;
            return (
              <li key={r.route_id} className="grid grid-cols-[1.5rem_1fr] gap-x-2">
                <span className="font-display text-lg font-semibold text-slate-500 tabular-nums">{r.rank}</span>
                <div className="min-w-0">
                  <div className="flex items-baseline justify-between gap-3">
                    <span className={`truncate text-sm font-semibold ${isRecommended ? 'text-blue-200' : 'text-slate-100'}`}>{r.route_name}</span>
                    <span className="font-display text-lg font-semibold tabular-nums text-slate-100 shrink-0">{formatMinutes(r.estimated_travel_minutes)}</span>
                  </div>
                  {/* Bar length is travel time relative to the slowest route. */}
                  <div className="mt-1 h-2 rounded-full bg-slate-800 overflow-hidden" aria-hidden="true">
                    <div
                      className={`h-full rounded-full ${isRecommended ? 'bg-blue-400' : 'bg-slate-500'}`}
                      style={{ width: `${(r.estimated_travel_minutes / slowest) * 100}%` }}
                    />
                  </div>
                  <p className="mt-1 text-xs text-slate-400 flex flex-wrap gap-x-3">
                    <span>{r.total_distance_km.toFixed(1)} km</span>
                    <span className="inline-flex items-center gap-1">
                      <span className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: worst ? CONGESTION_COLOR[worst] : '#80888f' }} aria-hidden="true" />
                      Worst: {worst ? CONGESTION_LABEL[worst] : 'No data'}
                    </span>
                  </p>
                </div>
              </li>
            );
          })}
        </ol>
      </section>
    </div>
  );
}
