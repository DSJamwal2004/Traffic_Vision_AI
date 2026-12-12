import { useState, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import { RouteSidebar } from './RouteSidebar';
import { RouteDetailView } from './RouteDetailView';
import { RouteComparisonView } from './RouteComparisonView';
import { RouteMap } from './RouteMap';
import { useRoutes } from '../../api/queries';
import { SPLIT_LAYOUT_QUERY, useMediaQuery } from '../../hooks/useMediaQuery';

export function RouteIntelligence() {
  const [searchParams, setSearchParams] = useSearchParams();
  
  // Single selection mode
  const urlRouteId = searchParams.get('route');
  
  // Comparison mode (comma-separated list of UUIDs)
  const compareParam = searchParams.get('compare');
  const urlCompareIds = compareParam ? compareParam.split(',').filter(Boolean) : [];
  
  const [isCompareMode, setIsCompareMode] = useState(urlCompareIds.length > 0);
  const [selectedRouteId, setSelectedRouteId] = useState<string | null>(urlRouteId);
  const [compareIds, setCompareIds] = useState<string[]>(urlCompareIds);

  // Side by side (tablet and up), show the first route on the map instead of an empty map.
  const { data: routes } = useRoutes();
  const isSplitLayout = useMediaQuery(SPLIT_LAYOUT_QUERY);
  const shownRouteId = selectedRouteId ?? (isSplitLayout ? routes?.[0]?.id ?? null : null);

  // Sync state from URL
  useEffect(() => {
    if (urlCompareIds.length > 0) {
      setIsCompareMode(true);
      setCompareIds(urlCompareIds);
      setSelectedRouteId(null);
    } else if (urlRouteId) {
      setIsCompareMode(false);
      setSelectedRouteId(urlRouteId);
      setCompareIds([]);
    }
  }, [urlRouteId, compareParam]); // eslint-disable-line react-hooks/exhaustive-deps

  const handleModeToggle = (compare: boolean) => {
    setIsCompareMode(compare);
    if (compare) {
      // Switch to compare, clear single selection from URL
      const currentIds = selectedRouteId ? [selectedRouteId] : [];
      setCompareIds(currentIds);
      if (currentIds.length > 0) {
        setSearchParams({ compare: currentIds.join(',') });
      } else {
        setSearchParams({ compare: '' }); // explicitly set empty string so we stay in compare mode URL wise? 
        // Actually, let's just clear route.
        const newParams = new URLSearchParams(searchParams);
        newParams.delete('route');
        setSearchParams(newParams);
      }
      setSelectedRouteId(null);
    } else {
      // Switch to single, keep the first compared route if exists
      const firstId = compareIds[0] || null;
      setSelectedRouteId(firstId);
      setCompareIds([]);
      if (firstId) {
        setSearchParams({ route: firstId });
      } else {
        setSearchParams({});
      }
    }
  };

  const handleSingleSelect = (id: string | null) => {
    setSelectedRouteId(id);
    if (id) {
      setSearchParams({ route: id });
    } else {
      setSearchParams({});
    }
  };

  const handleToggleCompare = (id: string) => {
    let newIds = [...compareIds];
    if (newIds.includes(id)) {
      newIds = newIds.filter(x => x !== id);
    } else {
      newIds.push(id);
    }
    setCompareIds(newIds);
    if (newIds.length > 0) {
      setSearchParams({ compare: newIds.join(',') });
    } else {
      // Keep compare mode, just empty selection
      const params = new URLSearchParams();
      params.set('compare', '');
      setSearchParams(params);
    }
  };

  return (
    <div className="flex flex-col md:flex-row h-full overflow-hidden">
      {/* Sidebar List */}
      <div className="w-full md:w-80 lg:w-96 flex-none border-r border-slate-800 bg-slate-950 flex flex-col h-1/3 md:h-full">
        <RouteSidebar 
          isCompareMode={isCompareMode}
          onModeChange={handleModeToggle}
          selectedRouteId={shownRouteId}
          onSingleSelect={handleSingleSelect}
          compareIds={compareIds}
          onToggleCompare={handleToggleCompare}
        />
      </div>
      
      {/* Main Workspace */}
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden h-2/3 md:h-full relative">
        <div className="flex-1 relative z-0">
          <RouteMap 
            selectedRouteId={isCompareMode ? null : shownRouteId} 
            compareIds={isCompareMode ? compareIds : []} 
          />
        </div>
        
        {/* Overlays / Bottom panels for details */}
        <div className="absolute inset-x-0 bottom-0 z-10 pointer-events-none p-4 max-h-[60%] overflow-y-auto flex flex-col justify-end">
          <div className="pointer-events-auto">
            {!isCompareMode && shownRouteId && (
              <RouteDetailView routeId={shownRouteId} />
            )}
            {isCompareMode && (
              <RouteComparisonView 
                routeIds={compareIds} 
                onSelectRecommended={(id) => {
                  handleModeToggle(false);
                  handleSingleSelect(id);
                }} 
              />
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
