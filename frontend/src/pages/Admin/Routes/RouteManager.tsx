import { useState } from 'react';
import { Route as RouteIcon, Edit2, Trash2, Plus, RefreshCw, AlertTriangle, ArrowRight, Minus, ListPlus } from 'lucide-react';
import { useRoutes, useDeleteRoute, useRoute, useSegments, useAddRouteSegment, useRemoveRouteSegment } from '../../../api/queries';
import type { RouteRead, RouteDetailRead } from '../../../api/models';
import { BaseMap } from '../../../components/ui/Map/BaseMap';

import { RouteForm } from './RouteForm';
import { ConfirmDialog } from '../../../components/ui/ConfirmDialog';
import { Link } from 'react-router-dom';

export function RouteManager() {
  const { data: routes, isLoading, error, refetch, isRefetching } = useRoutes();
  const deleteMutation = useDeleteRoute();
  
  const [selectedRouteId, setSelectedRouteId] = useState<string | null>(null);
  const { data: routeDetail, isLoading: isLoadingDetail } = useRoute(selectedRouteId);
  const { data: segments } = useSegments();

  const [isFormOpen, setIsFormOpen] = useState(false);
  const [isDeleting, setIsDeleting] = useState<RouteRead | null>(null);

  const handleEdit = () => {
    if (routeDetail) setIsFormOpen(true);
  };

  const handleCreate = () => {
    setSelectedRouteId(null);
    setIsFormOpen(true);
  };

  const handleDelete = async () => {
    if (!isDeleting) return;
    try {
      await deleteMutation.mutateAsync(isDeleting.id);
      setIsDeleting(null);
      if (selectedRouteId === isDeleting.id) {
        setSelectedRouteId(null);
      }
    } catch (err: any) {
      alert(err.message || 'Failed to delete route.');
      setIsDeleting(null);
    }
  };

  if (isLoading) {
    return (
      <div className="flex h-full items-center justify-center text-slate-400">
        <div className="animate-spin rounded-full h-8 w-8 border-4 border-slate-700 border-t-blue-500 mb-4"></div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex h-full items-center justify-center p-8">
        <div className="text-center">
          <AlertTriangle className="w-12 h-12 text-red-500 mx-auto mb-4" />
          <h2 className="text-lg font-semibold text-white mb-2">Error Loading Routes</h2>
          <p className="text-slate-400 mb-4">{(error as Error).message}</p>
          <button onClick={() => refetch()} className="px-4 py-2 bg-slate-800 text-white rounded-md hover:bg-slate-700">
            Try Again
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col md:flex-row overflow-hidden">
      {/* List Pane */}
      <div className={`w-full md:w-1/3 flex flex-col border-r border-slate-800 ${isFormOpen ? 'hidden md:flex' : 'flex'}`}>
        <div className="p-4 border-b border-slate-800 flex items-center justify-between bg-slate-900/50">
          <h2 className="text-lg font-semibold text-white flex items-center gap-2">
            <RouteIcon className="w-5 h-5 text-blue-500" />
            Routes ({routes?.length || 0})
          </h2>
          <div className="flex items-center gap-2">
            <button
              onClick={() => refetch()}
              className="p-1.5 text-slate-400 hover:text-white rounded-md hover:bg-slate-800 transition-colors"
              title="Refresh"
            >
              <RefreshCw className={`w-4 h-4 ${isRefetching ? 'animate-spin' : ''}`} />
            </button>
            <button
              onClick={handleCreate}
              className="p-1.5 bg-blue-600 text-white rounded-md hover:bg-blue-700 transition-colors"
              title="New Route"
            >
              <Plus className="w-4 h-4" />
            </button>
          </div>
        </div>
        
        <div className="flex-1 overflow-y-auto p-2 space-y-1">
          {routes?.map((route) => (
            <div
              key={route.id}
              onClick={() => {
                setSelectedRouteId(route.id);
                setIsFormOpen(false);
              }}
              className={`p-3 rounded-md cursor-pointer transition-colors border ${
                selectedRouteId === route.id
                  ? 'bg-slate-800/80 border-blue-500/50'
                  : 'bg-transparent border-transparent hover:bg-slate-800/50'
              }`}
            >
              <div className="flex items-start justify-between mb-1">
                <h3 className="text-sm font-medium text-white truncate pr-2">{route.name}</h3>
                {!route.is_active && (
                  <span className="text-[10px] px-1.5 py-0.5 rounded-full font-medium whitespace-nowrap bg-slate-500/10 text-slate-400">
                    INACTIVE
                  </span>
                )}
              </div>
              <p className="text-xs text-slate-400 truncate flex items-center gap-1">
                {route.origin_name} <ArrowRight className="w-3 h-3 mx-1" /> {route.destination_name}
              </p>
            </div>
          ))}
        </div>
      </div>

      {/* Detail/Form Pane */}
      <div className={`flex-1 bg-slate-950 overflow-y-auto ${!selectedRouteId && !isFormOpen ? 'hidden md:block' : 'block'}`}>
        {isFormOpen ? (
          <div className="p-6 max-w-4xl mx-auto">
            <RouteForm
              initialData={routeDetail || undefined}
              onSuccess={() => setIsFormOpen(false)}
              onCancel={() => setIsFormOpen(false)}
            />
          </div>
        ) : selectedRouteId && routeDetail ? (
          <div className="h-full flex flex-col">
            <div className="p-6 border-b border-slate-800 bg-slate-900/30">
              <div className="flex items-start justify-between mb-4">
                <div>
                  <h2 className="text-2xl font-bold text-white mb-1">{routeDetail.name}</h2>
                  <p className="text-slate-400 flex items-center">
                    {routeDetail.origin_name} <ArrowRight className="w-4 h-4 mx-2" /> {routeDetail.destination_name}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <Link
                    to={`/routes?route=${routeDetail.id}`}
                    className="flex items-center gap-2 px-3 py-1.5 bg-blue-500/10 hover:bg-blue-500/20 text-blue-400 rounded-md transition-colors text-sm font-medium mr-2"
                  >
                    View Intelligence
                  </Link>
                  <button
                    onClick={handleEdit}
                    className="flex items-center gap-2 px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-white rounded-md transition-colors text-sm font-medium"
                  >
                    <Edit2 className="w-4 h-4" />
                    Edit
                  </button>
                  <button
                    onClick={() => setIsDeleting(routeDetail)}
                    className="flex items-center gap-2 px-3 py-1.5 bg-red-500/10 hover:bg-red-500/20 text-red-400 rounded-md transition-colors text-sm font-medium"
                  >
                    <Trash2 className="w-4 h-4" />
                    Delete
                  </button>
                </div>
              </div>

              <div className="grid grid-cols-2 md:grid-cols-3 gap-4 mt-6">
                <div className="bg-slate-900 rounded-md p-3 border border-slate-800">
                  <p className="text-xs text-slate-500 mb-1">Status</p>
                  <p className="text-sm font-medium text-white">{routeDetail.is_active ? 'Active' : 'Inactive'}</p>
                </div>
                <div className="bg-slate-900 rounded-md p-3 border border-slate-800">
                  <p className="text-xs text-slate-500 mb-1">Total Distance</p>
                  <p className="text-sm font-medium text-white">{routeDetail.total_distance_km} km</p>
                </div>
                <div className="bg-slate-900 rounded-md p-3 border border-slate-800">
                  <p className="text-xs text-slate-500 mb-1">Segments Count</p>
                  <p className="text-sm font-medium text-white">{routeDetail.route_segments.length}</p>
                </div>
              </div>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 flex-1">
              {/* Route Segments List Manager */}
              <div className="border-r border-slate-800 flex flex-col bg-slate-950">
                <RouteSegmentsEditor routeDetail={routeDetail} />
              </div>
              
              {/* Map */}
              <div className="relative min-h-[300px]">
                <RouteMapPreview routeDetail={routeDetail} allSegments={segments || []} />
              </div>
            </div>
          </div>
        ) : isLoadingDetail ? (
           <div className="flex h-full items-center justify-center text-slate-400">
             <div className="animate-spin rounded-full h-8 w-8 border-4 border-slate-700 border-t-blue-500 mb-4"></div>
           </div>
        ) : (
          <div className="h-full flex items-center justify-center text-slate-500">
            <div className="text-center">
              <RouteIcon className="w-12 h-12 mx-auto mb-4 opacity-20" />
              <p>Select a route to view details or create a new one.</p>
            </div>
          </div>
        )}
      </div>

      <ConfirmDialog
        isOpen={!!isDeleting}
        title="Delete Route"
        message={`Are you sure you want to soft-delete route "${isDeleting?.name}"?\n\nThe route and its segment associations will be archived.`}
        confirmText="Delete"
        onConfirm={handleDelete}
        onCancel={() => setIsDeleting(null)}
        isLoading={deleteMutation.isPending}
      />
    </div>
  );
}

// ── SUB-COMPONENT: RouteSegmentsEditor ──────────────────────────────────────────────

function RouteSegmentsEditor({ routeDetail }: { routeDetail: RouteDetailRead }) {
  const { data: allSegments } = useSegments();
  const addSegmentMutation = useAddRouteSegment();
  const removeSegmentMutation = useRemoveRouteSegment();

  const [segmentIdToAdd, setSegmentIdToAdd] = useState('');
  const [sequenceOrder, setSequenceOrder] = useState<number>(
    routeDetail.route_segments.length > 0 
      ? Math.max(...routeDetail.route_segments.map(s => s.sequence_order)) + 1 
      : 1
  );

  const handleAdd = async () => {
    if (!segmentIdToAdd || !sequenceOrder) return;
    try {
      await addSegmentMutation.mutateAsync({
        routeId: routeDetail.id,
        data: {
          segment_id: segmentIdToAdd,
          sequence_order: sequenceOrder,
        }
      });
      setSegmentIdToAdd('');
      setSequenceOrder(prev => prev + 1);
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to add segment to route.');
    }
  };

  const handleRemove = async (segmentId: string) => {
    try {
      await removeSegmentMutation.mutateAsync({
        routeId: routeDetail.id,
        segmentId,
      });
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to remove segment.');
    }
  };

  const sortedSegments = [...routeDetail.route_segments].sort((a, b) => a.sequence_order - b.sequence_order);

  // Filter out segments already in the route for the dropdown
  const availableSegments = allSegments?.filter(
    s => !routeDetail.route_segments.some(rs => rs.segment_id === s.id)
  ) || [];

  return (
    <div className="flex flex-col h-full">
      <div className="p-4 border-b border-slate-800 bg-slate-900/50">
        <h3 className="text-sm font-semibold text-white mb-3 flex items-center gap-2">
          <ListPlus className="w-4 h-4 text-blue-500" />
          Manage Route Segments
        </h3>
        <div className="flex items-end gap-2">
          <div className="flex-1 space-y-1">
            <label className="text-xs text-slate-400">Segment</label>
            <select
              value={segmentIdToAdd}
              onChange={(e) => setSegmentIdToAdd(e.target.value)}
              className="w-full bg-slate-950 border border-slate-800 rounded-md px-2 py-1.5 text-sm text-white focus:outline-none focus:ring-1 focus:ring-blue-500"
            >
              <option value="">-- Select Segment --</option>
              {availableSegments.map(s => (
                <option key={s.id} value={s.id}>{s.name} ({s.length_km}km)</option>
              ))}
            </select>
          </div>
          <div className="w-20 space-y-1">
            <label className="text-xs text-slate-400">Order</label>
            <input
              type="number"
              min="1"
              value={sequenceOrder}
              onChange={(e) => setSequenceOrder(parseInt(e.target.value) || 1)}
              className="w-full bg-slate-950 border border-slate-800 rounded-md px-2 py-1.5 text-sm text-white focus:outline-none focus:ring-1 focus:ring-blue-500"
            />
          </div>
          <button
            onClick={handleAdd}
            disabled={!segmentIdToAdd || addSegmentMutation.isPending}
            className="px-3 py-1.5 bg-blue-600 hover:bg-blue-700 text-white rounded-md transition-colors disabled:opacity-50 text-sm font-medium h-[34px]"
          >
            Add
          </button>
        </div>
      </div>
      
      <div className="flex-1 p-2 overflow-y-auto space-y-1 bg-slate-950">
        {sortedSegments.map(rs => {
          const segInfo = allSegments?.find(s => s.id === rs.segment_id);
          return (
            <div key={rs.id} className="flex items-center gap-3 p-2 bg-slate-900 rounded border border-slate-800/50">
              <span className="flex-shrink-0 w-6 h-6 rounded-full bg-slate-800 text-slate-300 text-xs flex items-center justify-center font-medium">
                {rs.sequence_order}
              </span>
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-white truncate">{segInfo?.name || 'Unknown Segment'}</p>
                <p className="text-xs text-slate-500 truncate">{segInfo?.start_point} → {segInfo?.end_point}</p>
              </div>
              <button
                onClick={() => handleRemove(rs.segment_id)}
                disabled={removeSegmentMutation.isPending}
                className="p-1.5 text-slate-500 hover:text-red-400 hover:bg-red-500/10 rounded-md transition-colors disabled:opacity-50"
              >
                <Minus className="w-4 h-4" />
              </button>
            </div>
          );
        })}
        {sortedSegments.length === 0 && (
          <div className="p-4 text-center text-slate-500 text-sm">
            No segments added to this route yet.
          </div>
        )}
      </div>
    </div>
  );
}

// ── SUB-COMPONENT: RouteMapPreview ──────────────────────────────────────────────────

function RouteMapPreview({ routeDetail, allSegments }: { routeDetail: RouteDetailRead, allSegments: any[] }) {
  const routeSegmentsData = routeDetail.route_segments
    .map(rs => allSegments.find(s => s.id === rs.segment_id))
    .filter(Boolean);

  if (routeSegmentsData.length === 0) {
    return (
      <div className="h-full w-full flex items-center justify-center bg-slate-900 border-l border-slate-800">
        <p className="text-slate-500 text-sm">Add segments to preview route geometry.</p>
      </div>
    );
  }

  // Calculate center of all segments
  // const lats = routeSegmentsData.flatMap(s => [s.start_latitude, s.end_latitude]);
  // const lons = routeSegmentsData.flatMap(s => [s.start_longitude, s.end_longitude]);

  return (
    <div className="absolute inset-0">
      <BaseMap
        selectedSegmentId={null}
        onSegmentSelect={() => {}}
        heatmapData={routeSegmentsData.map(segment => ({
          segment_id: segment.id,
          recorded_at: new Date().toISOString(),
          vehicle_count: 0,
          average_speed_kmh: segment.speed_limit_kmh,
          congestion_level: 'FREE_FLOW',
          start_latitude: segment.start_latitude,
          start_longitude: segment.start_longitude,
          end_latitude: segment.end_latitude,
          end_longitude: segment.end_longitude
        }))}
      />
    </div>
  );
}
