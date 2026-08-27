import { useState } from 'react';
import { MapPin, Edit2, Trash2, Plus, RefreshCw, AlertTriangle, Camera } from 'lucide-react';
import { useSegments, useDeleteSegment, useCameras } from '../../../api/queries';
import type { SegmentRead } from '../../../api/models';
import { BaseMap } from '../../../components/ui/Map/BaseMap';

import { SegmentForm } from './SegmentForm';
import { ConfirmDialog } from '../../../components/ui/ConfirmDialog';
import { Link } from 'react-router-dom';

export function SegmentManager() {
  const { data: segments, isLoading, error, refetch, isRefetching } = useSegments();
  const { data: cameras } = useCameras();
  const deleteMutation = useDeleteSegment();

  const [selectedSegment, setSelectedSegment] = useState<SegmentRead | null>(null);
  const [isFormOpen, setIsFormOpen] = useState(false);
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
          <h2 className="text-lg font-semibold text-white mb-2">Error Loading Segments</h2>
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
            <MapPin className="w-5 h-5 text-blue-500" />
            Segments ({segments?.length || 0})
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
              title="New Segment"
            >
              <Plus className="w-4 h-4" />
            </button>
          </div>
        </div>
        
        <div className="flex-1 overflow-y-auto p-2 space-y-1">
          {segments?.map((segment) => (
            <div
              key={segment.id}
              onClick={() => {
                setSelectedSegment(segment);
                setIsFormOpen(false);
              }}
              className={`p-3 rounded-md cursor-pointer transition-colors border ${
                selectedSegment?.id === segment.id
                  ? 'bg-slate-800/80 border-blue-500/50'
                  : 'bg-transparent border-transparent hover:bg-slate-800/50'
              }`}
            >
              <div className="flex items-start justify-between mb-1">
                <h3 className="text-sm font-medium text-white truncate pr-2">{segment.name}</h3>
                <span className={`text-[10px] px-1.5 py-0.5 rounded-full font-medium whitespace-nowrap ${
                  segment.status === 'ACTIVE' ? 'bg-emerald-500/10 text-emerald-400' :
                  segment.status === 'INACTIVE' ? 'bg-slate-500/10 text-slate-400' :
                  segment.status === 'MAINTENANCE' ? 'bg-yellow-500/10 text-yellow-400' :
                  'bg-red-500/10 text-red-400'
                }`}>
                  {segment.status}
                </span>
              </div>
              <p className="text-xs text-slate-400 truncate">
                {segment.start_point} → {segment.end_point}
              </p>
            </div>
          ))}
        </div>
      </div>

      {/* Detail/Form Pane */}
      <div className={`flex-1 bg-slate-950 overflow-y-auto ${!selectedSegment && !isFormOpen ? 'hidden md:block' : 'block'}`}>
        {isFormOpen ? (
          <div className="p-6 max-w-4xl mx-auto">
            <SegmentForm
              initialData={selectedSegment || undefined}
              onSuccess={() => setIsFormOpen(false)}
              onCancel={() => setIsFormOpen(false)}
            />
          </div>
        ) : selectedSegment ? (
          <div className="h-full flex flex-col">
            <div className="p-6 border-b border-slate-800 bg-slate-900/30">
              <div className="flex items-start justify-between mb-4">
                <div>
                  <h2 className="text-2xl font-bold text-white mb-1">{selectedSegment.name}</h2>
                  <p className="text-slate-400">
                    {selectedSegment.start_point} → {selectedSegment.end_point}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <Link
                    to={`/traffic?segment=${selectedSegment.id}`}
                    className="flex items-center gap-2 px-3 py-1.5 bg-blue-500/10 hover:bg-blue-500/20 text-blue-400 rounded-md transition-colors text-sm font-medium mr-2"
                  >
                    View Traffic
                  </Link>
                  <button
                    onClick={() => handleEdit(selectedSegment)}
                    className="flex items-center gap-2 px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-white rounded-md transition-colors text-sm font-medium"
                  >
                    <Edit2 className="w-4 h-4" />
                    Edit
                  </button>
                  <button
                    onClick={() => setIsDeleting(selectedSegment)}
                    className="flex items-center gap-2 px-3 py-1.5 bg-red-500/10 hover:bg-red-500/20 text-red-400 rounded-md transition-colors text-sm font-medium"
                  >
                    <Trash2 className="w-4 h-4" />
                    Delete
                  </button>
                </div>
              </div>

              <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mt-6">
                <div className="bg-slate-900 rounded-md p-3 border border-slate-800">
                  <p className="text-xs text-slate-500 mb-1">Status</p>
                  <p className="text-sm font-medium text-white">{selectedSegment.status}</p>
                </div>
                <div className="bg-slate-900 rounded-md p-3 border border-slate-800">
                  <p className="text-xs text-slate-500 mb-1">Length</p>
                  <p className="text-sm font-medium text-white">{selectedSegment.length_km} km</p>
                </div>
                <div className="bg-slate-900 rounded-md p-3 border border-slate-800">
                  <p className="text-xs text-slate-500 mb-1">Speed Limit</p>
                  <p className="text-sm font-medium text-white">{selectedSegment.speed_limit_kmh} km/h</p>
                </div>
                <div className="bg-slate-900 rounded-md p-3 border border-slate-800">
                  <p className="text-xs text-slate-500 mb-1">Associated Camera</p>
                  <p className="text-sm font-medium text-white flex items-center gap-1">
                    {associatedCamera ? (
                      <>
                        <Camera className="w-3 h-3 text-blue-400" />
                        <span className="truncate">{associatedCamera.name}</span>
                      </>
                    ) : 'None'}
                  </p>
                </div>
              </div>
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
                  congestion_level: 'FREE_FLOW',
                  start_latitude: selectedSegment.start_latitude,
                  start_longitude: selectedSegment.start_longitude,
                  end_latitude: selectedSegment.end_latitude,
                  end_longitude: selectedSegment.end_longitude
                }]}
              />
            </div>
          </div>
        ) : (
          <div className="h-full flex items-center justify-center text-slate-500">
            <div className="text-center">
              <MapPin className="w-12 h-12 mx-auto mb-4 opacity-20" />
              <p>Select a segment to view details or create a new one.</p>
            </div>
          </div>
        )}
      </div>

      <ConfirmDialog
        isOpen={!!isDeleting}
        title="Delete Segment"
        message={`Are you sure you want to delete segment "${isDeleting?.name}"?\n\nIf this segment is in use by routes or has historical traffic data, deletion may fail with a conflict error.`}
        confirmText="Delete"
        onConfirm={handleDelete}
        onCancel={() => setIsDeleting(null)}
        isLoading={deleteMutation.isPending}
      />
    </div>
  );
}
