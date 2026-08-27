import { useRoutes } from '../../api/queries';
import { Spinner } from '../../components/ui/Spinner';
import { AlertCircle, Check, Map } from 'lucide-react';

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

  return (
    <div className="flex flex-col h-full bg-slate-900 border-r border-slate-800">
      <div className="p-4 border-b border-slate-800 flex flex-col gap-3">
        <div>
          <h2 className="text-lg font-bold text-slate-100 flex items-center gap-2">
            <Map className="w-5 h-5 text-blue-400" />
            Route Intelligence
          </h2>
          <p className="text-xs text-slate-400 mt-1">Discover, estimate, and compare routes.</p>
        </div>
        
        <div className="flex bg-slate-950 rounded-lg p-1 border border-slate-800">
          <button
            onClick={() => onModeChange(false)}
            className={`flex-1 text-xs font-medium py-1.5 rounded-md transition-colors ${!isCompareMode ? 'bg-blue-600 text-white' : 'text-slate-400 hover:text-slate-200'}`}
          >
            Single View
          </button>
          <button
            onClick={() => onModeChange(true)}
            className={`flex-1 text-xs font-medium py-1.5 rounded-md transition-colors ${isCompareMode ? 'bg-blue-600 text-white' : 'text-slate-400 hover:text-slate-200'}`}
          >
            Compare Routes
          </button>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-2 space-y-1">
        {isLoading && (
          <div className="flex justify-center p-8">
            <Spinner size={24} />
          </div>
        )}
        
        {isError && (
          <div className="text-red-400 text-sm p-4 text-center border border-red-900/50 bg-red-950/20 rounded mx-2 mt-2 flex flex-col items-center gap-2">
            <AlertCircle className="w-5 h-5" />
            Failed to load routes.
          </div>
        )}
        
        {routes && routes.length === 0 && (
          <div className="text-slate-500 text-sm p-4 text-center">
            No routes available.
          </div>
        )}

        {routes?.map((route) => {
          const isSelected = isCompareMode 
            ? compareIds.includes(route.id) 
            : selectedRouteId === route.id;
            
          return (
            <button
              key={route.id}
              onClick={() => isCompareMode ? onToggleCompare(route.id) : onSingleSelect(route.id)}
              className={`w-full text-left p-3 rounded-lg border transition-all ${
                isSelected 
                  ? 'bg-blue-900/20 border-blue-600/50' 
                  : 'bg-slate-950 border-slate-800 hover:border-slate-700'
              }`}
            >
              <div className="flex justify-between items-start">
                <div>
                  <h3 className={`text-sm font-semibold ${isSelected ? 'text-blue-400' : 'text-slate-200'}`}>
                    {route.name}
                  </h3>
                  <div className="text-xs text-slate-500 mt-1 flex flex-col gap-0.5">
                    <span className="truncate block">From: {route.origin_name}</span>
                    <span className="truncate block">To: {route.destination_name}</span>
                  </div>
                </div>
                {isSelected && (
                  <Check className="w-4 h-4 text-blue-500 flex-none ml-2" />
                )}
              </div>
              <div className="mt-3 flex gap-2">
                <span className="text-[10px] bg-slate-800 text-slate-300 px-2 py-0.5 rounded-full">
                  {route.total_distance_km.toFixed(1)} km
                </span>
                {!route.is_active && (
                  <span className="text-[10px] bg-red-900/30 text-red-400 px-2 py-0.5 rounded-full">
                    Inactive
                  </span>
                )}
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}
