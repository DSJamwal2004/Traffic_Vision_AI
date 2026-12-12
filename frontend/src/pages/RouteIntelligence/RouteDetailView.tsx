import { useRoute, useRouteTraffic, useRouteEstimate } from '../../api/queries';
import { Spinner } from '../../components/ui/Spinner';
import { CONGESTION_COLOR, CONGESTION_LABEL } from '../../components/ui/congestion';
import type { CongestionLevel } from '../../api/models';
import { AlertTriangle } from 'lucide-react';

interface Props {
  routeId: string;
}

const formatMinutes = (mins: number) => {
  if (mins < 60) return `${Math.round(mins)} min`;
  const h = Math.floor(mins / 60);
  const m = Math.round(mins % 60);
  return `${h}h ${m}m`;
};

export function RouteDetailView({ routeId }: Props) {
  const { data: route, isLoading: routeLoading, isError: routeError } = useRoute(routeId);
  const { data: traffic, isLoading: trafficLoading } = useRouteTraffic(routeId);
  const { data: estimate, isLoading: estimateLoading } = useRouteEstimate(routeId);

  if (routeLoading) {
    return (
      <div className="rounded-md border border-slate-700 bg-slate-900/95 p-4 flex justify-center">
        <Spinner size={24} />
      </div>
    );
  }

  if (routeError || !route) {
    return (
      <div role="alert" className="rounded-md border border-red-500/30 bg-slate-900/95 p-4 flex gap-2 items-center text-sm text-red-300">
        <AlertTriangle className="w-4 h-4" aria-hidden="true" /> Route details could not be loaded.
      </div>
    );
  }

  const worst = traffic?.worst_congestion_level as CongestionLevel | null | undefined;

  return (
    <div className="rounded-md border border-slate-700 bg-slate-900/95 backdrop-blur-md shadow-2xl grid md:grid-cols-[1fr_auto_1fr]">
      <div className="p-4 min-w-0">
        <h3 className="font-display text-xl font-bold tracking-wide text-slate-50">{route.name}</h3>
        <p className="mt-1 text-sm text-slate-300 truncate">
          {route.origin_name} <span className="text-slate-500">to</span> {route.destination_name}
        </p>
        <p className="mt-1 text-sm text-slate-400">{route.total_distance_km.toFixed(1)} km total distance</p>
      </div>

      {/* Travel time on a roadside message board, the way drivers see it. */}
      <div className="vms m-3 rounded-md px-5 py-3 flex flex-col justify-center min-w-[200px]">
        <span className="vms-label text-xs">Travel time to {route.destination_name}</span>
        {estimateLoading ? (
          <Spinner size={20} className="mt-2 text-[#ffb81f]" />
        ) : estimate ? (
          <span className="vms-figure mt-1 text-4xl uppercase">{formatMinutes(estimate.estimated_travel_minutes)}</span>
        ) : (
          <span className="vms-figure mt-1 text-xl uppercase">Unavailable</span>
        )}
      </div>

      <div className="p-4 flex flex-col justify-center gap-1.5">
        {trafficLoading ? (
          <Spinner size={20} />
        ) : traffic ? (
          <>
            <p className="flex items-center gap-2 text-[15px] font-semibold text-slate-100">
              <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: worst ? CONGESTION_COLOR[worst] : '#80888f' }} aria-hidden="true" />
              Worst: {worst ? CONGESTION_LABEL[worst] : 'No data'}
            </p>
            <p className="text-sm text-slate-400">
              Conditions reported on {traffic.segments_with_readings} of {traffic.segment_count} segments.
            </p>
            {estimate && (
              <p className="text-xs text-slate-500">
                Estimate uses {estimate.segments_with_readings} of {estimate.segment_count} live segment readings.
              </p>
            )}
          </>
        ) : (
          <span className="text-sm text-slate-500">Traffic data unavailable</span>
        )}
      </div>
    </div>
  );
}
