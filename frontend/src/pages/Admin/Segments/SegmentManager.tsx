import { useState } from 'react';
import { MapPin, Edit2, Trash2, Plus, RefreshCw, AlertTriangle, Camera } from 'lucide-react';
import { useSegments, useDeleteSegment, useCameras } from '../../../api/queries';
import type { SegmentRead } from '../../../api/models';
import { BaseMap } from '../../../components/ui/Map/BaseMap';

import { SegmentForm } from './SegmentForm';
import { ConfirmDialog } from '../../../components/ui/ConfirmDialog';
import { Link } from 'react-router-dom';
import { segmentEnds } from '../../../api/places';
import { SPLIT_LAYOUT_QUERY, useMediaQuery } from '../../../hooks/useMediaQuery';
import { EmptyState, FactGrid, SEGMENT_STATUS_TONE, StatusPill, humanize } from '../../../components/ui/primitives';

export function SegmentManager() {
  const { data: segments, isLoading, error, refetch, isRefetching } = useSegments();
  const { data: cameras } = useCameras();
  const deleteMutation = useDeleteSegment();

  const [pickedSegment, setSelectedSegment] = useState<SegmentRead | null>(null);
  const [isFormOpen, setIsFormOpen] = useState(false);
  // Side by side (tablet and up), show the first segment instead of an empty detail
  // pane. Forms use only what the user picked, so "new" never starts pre-filled.
  const isSplitLayout = useMediaQuery(SPLIT_LAYOUT_QUERY);
  const selectedSegment = pickedSegment ?? (isSplitLayout ? segments?.[0] ?? null : null);
  const [isDeleting, setIsDeleting] = useState<SegmentRead | null>(null);

  const handleEdit = (segment: SegmentRead) => {
    setSelectedSegment(segment);
    setIsFormOpen(true);
  };

  const handleCreate = () => {
    setSelectedSegment(null);
    setIsFormOpen(true);
  };

  const handleDelete = async () => {
    if (!isDeleting) return;
    try {
      await deleteMutation.mutateAsync(isDeleting.id);
      setIsDeleting(null);
      if (selectedSegment?.id === isDeleting.id) {
        setSelectedSegment(null);
      }
    } catch (err: any) {
      alert(err.message || 'Failed to delete segment. It may be in use.');
      setIsDeleting(null);
    }
  };

  const associatedCamera = selectedSegment?.camera_id 
    ? cameras?.find(c => c.id === selectedSegment.camera_id)
    : null;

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
          <h2 className="font-display text-lg font-semibold text-slate-100 mb-2">Segments could not be loaded</h2>
          <p className="text-slate-400 mb-4">{(error as Error).message}</p>
          <button onClick={() => refetch()} className="btn btn-secondary">
            Try again
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col md:flex-row overflow-hidden">
      {/* List Pane */}
      <div className={`w-full md:w-1/3 flex flex-col border-r border-slate-800 ${isFormOpen ? 'hidden md:flex' : 'flex'}`}>
        <div className="px-4 py-3 border-b border-slate-800 flex items-center justify-between">
          <h2 className="font-display text-lg font-semibold tracking-wide text-slate-100">
            Segments <span className="text-slate-500 font-medium">({segments?.length || 0})</span>
          </h2>
          <div className="flex items-center gap-2">
            <button
              onClick={() => refetch()}
              className="p-1.5 text-slate-400 hover:text-white rounded-md hover:bg-slate-800 transition-colors"
              title="Refresh" aria-label="Refresh segments"
            >
              <RefreshCw className={`w-4 h-4 ${isRefetching ? 'animate-spin' : ''}`} />
            </button>
            <button
              onClick={handleCreate}
              className="btn-icon btn-primary"
              title="New segment" aria-label="New segment"
            >
              <Plus className="w-4 h-4" />
            </button>
          </div>
        </div>
        
        <div className="flex-1 overflow-y-auto p-2 space-y-1">
          {segments?.map((segment) => (
            <button
              type="button"
              key={segment.id}
              aria-current={selectedSegment?.id === segment.id ? 'true' : undefined}
              onClick={() => {
                setSelectedSegment(segment);
                setIsFormOpen(false);
              }}
              className={`w-full text-left px-3 py-2.5 rounded-md transition-colors duration-150 border ${
                selectedSegment?.id === segment.id
                  ? 'bg-slate-800 border-blue-500/60'
                  : 'bg-transparent border-transparent hover:bg-slate-800/60'
              }`}
            >
              <span className="flex items-start justify-between gap-2">
                <span className="text-[15px] font-medium text-slate-100 truncate">{segment.name}</span>
                <StatusPill tone={SEGMENT_STATUS_TONE[segment.status] ?? 'grey'} className="shrink-0">{humanize(segment.status)}</StatusPill>
              </span>
              <span className="mt-0.5 block text-sm text-slate-400 truncate">
                {segmentEnds(segment.start_point, segment.end_point, " → ")}
              </span>
            </button>
          ))}
        </div>
      </div>

      {/* Detail/Form Pane */}
      <div className={`flex-1 overflow-y-auto ${!selectedSegment && !isFormOpen ? 'hidden md:block' : 'block'}`}>
        {isFormOpen ? (
          <div className="p-6 max-w-4xl mx-auto">
            <SegmentForm
              initialData={pickedSegment || undefined}
              onSuccess={() => setIsFormOpen(false)}
              onCancel={() => setIsFormOpen(false)}
            />
          </div>
        ) : selectedSegment ? (
          <div className="h-full flex flex-col">
            <div className="p-6 border-b border-slate-800">
              <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-4 mb-5">
                <div className="min-w-0">
                  <h2 className="font-display text-2xl font-bold tracking-wide text-slate-50">{selectedSegment.name}</h2>
                  <p className="mt-1 text-slate-400">
                    {segmentEnds(selectedSegment.start_point, selectedSegment.end_point, " → ")}
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <Link to={`/traffic?segment=${selectedSegment.id}`} className="btn btn-sm btn-ghost">
                    View traffic
                  </Link>
                  <button
                    onClick={() => handleEdit(selectedSegment)}
                    className="btn btn-sm btn-secondary"
                  >
                    <Edit2 className="w-4 h-4" />
                    Edit
                  </button>
                  <button
                    onClick={() => setIsDeleting(selectedSegment)}
                    className="btn btn-sm btn-danger"
                  >
                    <Trash2 className="w-4 h-4" />
                    Delete
                  </button>
                </div>
              </div>

              <FactGrid
                columns={3}
                items={[
                  { label: 'Status', value: <StatusPill tone={SEGMENT_STATUS_TONE[selectedSegment.status] ?? 'grey'}>{humanize(selectedSegment.status)}</StatusPill> },
                  { label: 'Length', value: `${selectedSegment.length_km} km` },
                  { label: 'Speed limit', value: `${selectedSegment.speed_limit_kmh} km/h` },
                  {
                    label: 'Usual speed',
                    value: selectedSegment.free_flow_speed_kmh
                      ? `${Math.round(selectedSegment.free_flow_speed_kmh)} km/h (measured)`
                      : 'Not measured yet',
                  },
                  {
                    label: 'Live data point',
                    value: selectedSegment.probe_latitude != null ? 'Calibrated to the road' : 'Segment midpoint',
                  },
                  {
                    label: 'Camera',
                    value: associatedCamera ? (
                      <span className="inline-flex items-center gap-1.5">
                        <Camera className="w-3.5 h-3.5 text-slate-400" aria-hidden="true" />
                        {associatedCamera.name}
                      </span>
                    ) : 'None',
                  },
                ]}
              />
            </div>

            <div className="flex-1 relative min-h-[300px]">
              <BaseMap 
                selectedSegmentId={selectedSegment.id}
                onSegmentSelect={() => {}}
                heatmapData={[{
                  segment_id: selectedSegment.id,
                  recorded_at: new Date().toISOString(),
                  vehicle_count: 0,
                  average_speed_kmh: selectedSegment.speed_limit_kmh,
                  congestion_level: 'UNKNOWN' as never,
                  start_latitude: selectedSegment.start_latitude,
                  start_longitude: selectedSegment.start_longitude,
                  end_latitude: selectedSegment.end_latitude,
                  end_longitude: selectedSegment.end_longitude
                }]}
              />
            </div>
          </div>
        ) : (
          <div className="h-full grid place-items-center">
            <EmptyState icon={MapPin} title="Pick a segment" hint="Its details and map open here, or add a new one with the + button." />
          </div>
        )}
      </div>

      <ConfirmDialog
        isOpen={!!isDeleting}
        title="Delete segment"
        message={`Are you sure you want to delete segment "${isDeleting?.name}"?\n\nIf this segment is in use by routes or has historical traffic data, deletion may fail with a conflict error.`}
        confirmText="Delete"
        onConfirm={handleDelete}
        onCancel={() => setIsDeleting(null)}
        isLoading={deleteMutation.isPending}
      />
    </div>
  );
}
