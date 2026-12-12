import { useRoutes } from '../../api/queries';
import { Skeleton } from '../../components/ui/Skeleton';
import { EmptyState } from '../../components/ui/primitives';
import { AlertCircle, Check, Route as RouteIcon } from 'lucide-react';

interface Props {
  isCompareMode: boolean;
  onModeChange: (compare: boolean) => void;
  selectedRouteId: string | null;
  onSingleSelect: (id: string | null) => void;
  compareIds: string[];
  onToggleCompare: (id: string) => void;
}

export function RouteSidebar({
  isCompareMode,
  onModeChange,
  selectedRouteId,
  onSingleSelect,
  compareIds,
  onToggleCompare
}: Props) {
  const { data: routes, isLoading, isError } = useRoutes();

  const modeButton = (compare: boolean, label: string) => (
    <button
      type="button"
      aria-pressed={isCompareMode === compare}
      onClick={() => onModeChange(compare)}
      className={`flex-1 h-8 rounded text-sm font-medium transition-colors duration-150 ${
        isCompareMode === compare ? 'bg-slate-700 text-slate-50' : 'text-slate-400 hover:text-slate-100'
      }`}
    >
      {label}
    </button>
  );

  return (
    <div className="flex flex-col h-full border-r border-slate-800">
      <div className="p-4 border-b border-slate-800 flex flex-col gap-3">
        <h2 className="sr-only">Route Intelligence</h2>
        <p className="text-sm text-slate-400">
          {isCompareMode ? 'Pick two or more routes to compare their travel times.' : 'Live travel time and conditions for each monitored route.'}
        </p>
        <div className="flex gap-1 rounded-md border border-slate-800 bg-slate-950 p-1" role="group" aria-label="View">
          {modeButton(false, 'One route')}
          {modeButton(true, 'Compare routes')}
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-3 space-y-2">
        {isLoading && [0, 1, 2].map((i) => <Skeleton key={i} className="h-28 w-full rounded-md" />)}

        {isError && (
          <p role="alert" className="flex items-center gap-2 rounded-md border border-red-500/30 p-3 text-sm text-red-300">
            <AlertCircle className="w-4 h-4" aria-hidden="true" /> Routes could not be loaded.
          </p>
        )}

        {routes && routes.length === 0 && (
          <EmptyState icon={RouteIcon} title="No routes available." hint="An administrator can create routes from segments under Manage routes." />
        )}

        {routes?.map((route) => {
          const isSelected = isCompareMode ? compareIds.includes(route.id) : selectedRouteId === route.id;
          return (
            <button
              key={route.id}
              type="button"
              aria-pressed={isSelected}
              onClick={() => (isCompareMode ? onToggleCompare(route.id) : onSingleSelect(route.id))}
              className={`w-full text-left rounded-md border p-4 transition-colors duration-150 ${
                isSelected ? 'border-blue-500/70 bg-slate-800' : 'border-slate-800 bg-slate-900 hover:border-slate-600'
              } ${!route.is_active ? 'opacity-70' : ''}`}
            >
              <span className="flex items-start justify-between gap-3">
                <span className="text-[15px] font-semibold text-slate-100 leading-snug">{route.name}</span>
                {isCompareMode ? (
                  <span
                    aria-hidden="true"
                    className={`mt-0.5 grid place-items-center w-5 h-5 shrink-0 rounded border ${isSelected ? 'bg-blue-600 border-blue-500' : 'border-slate-600'}`}
                  >
                    {isSelected && <Check className="w-3.5 h-3.5 text-white" />}
                  </span>
                ) : (
                  <span className="font-display text-xl font-semibold leading-none tabular-nums text-slate-100 shrink-0">
                    {route.total_distance_km.toFixed(1)}
                    <span className="ml-0.5 text-sm font-medium text-slate-400">km</span>
                  </span>
                )}
              </span>
              {/* The journey drawn as a short route line: origin, dashed road, destination. */}
              <span className="mt-3 grid grid-cols-[12px_1fr] gap-x-2 text-sm">
                <span className="mt-1.5 w-2.5 h-2.5 rounded-full border-2 border-slate-400" aria-hidden="true" />
                <span className="text-slate-300 truncate"><span className="sr-only">From </span>{route.origin_name}</span>
                <span className="mx-auto my-0.5 w-0 h-3 border-l-2 border-dashed border-slate-600" aria-hidden="true" />
                <span />
                <span className="mt-1.5 w-2.5 h-2.5 rounded-full bg-blue-400" aria-hidden="true" />
                <span className="text-slate-300 truncate"><span className="sr-only">To </span>{route.destination_name}</span>
              </span>
              {(!route.is_active || isCompareMode) && (
                <span className="mt-3 block text-xs text-slate-500">
                  {isCompareMode && `${route.total_distance_km.toFixed(1)} km`}
                  {!route.is_active && <span className="ml-2 text-red-300">Inactive</span>}
                </span>
              )}
            </button>
          );
        })}
      </div>
    </div>
  );
}
