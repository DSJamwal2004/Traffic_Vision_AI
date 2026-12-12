import { useState } from 'react';
import { Camera, Edit2, Trash2, Plus, RefreshCw, AlertTriangle, MapPin } from 'lucide-react';
import { useCameras, useDeleteCamera } from '../../../api/queries';
import type { CameraRead } from '../../../api/models';
import { BaseMap } from '../../../components/ui/Map/BaseMap';

import { CameraForm } from './CameraForm';
import { ConfirmDialog } from '../../../components/ui/ConfirmDialog';
import { SPLIT_LAYOUT_QUERY, useMediaQuery } from '../../../hooks/useMediaQuery';
import { EmptyState, FactGrid, SEGMENT_STATUS_TONE, StatusPill, humanize } from '../../../components/ui/primitives';

export function CameraManager() {
  const { data: cameras, isLoading, error, refetch, isRefetching } = useCameras();
  const deleteMutation = useDeleteCamera();

  const [pickedCamera, setSelectedCamera] = useState<CameraRead | null>(null);
  const [isFormOpen, setIsFormOpen] = useState(false);
  // Side by side (tablet and up), show the first camera instead of an empty detail
  // pane. Forms use only what the user picked, so "new" never starts pre-filled.
  const isSplitLayout = useMediaQuery(SPLIT_LAYOUT_QUERY);
  const selectedCamera = pickedCamera ?? (isSplitLayout ? cameras?.[0] ?? null : null);
  const [isDeleting, setIsDeleting] = useState<CameraRead | null>(null);

  const handleEdit = (camera: CameraRead) => {
    setSelectedCamera(camera);
    setIsFormOpen(true);
  };

  const handleCreate = () => {
    setSelectedCamera(null);
    setIsFormOpen(true);
  };

  const handleDelete = async () => {
    if (!isDeleting) return;
    try {
      await deleteMutation.mutateAsync(isDeleting.id);
      setIsDeleting(null);
      if (selectedCamera?.id === isDeleting.id) {
        setSelectedCamera(null);
      }
    } catch (err: any) {
      alert(err.message || 'Failed to delete camera.');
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
          <h2 className="font-display text-lg font-semibold text-slate-100 mb-2">Cameras could not be loaded</h2>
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
            Cameras <span className="text-slate-500 font-medium">({cameras?.length || 0})</span>
          </h2>
          <div className="flex items-center gap-2">
            <button
              onClick={() => refetch()}
              className="p-1.5 text-slate-400 hover:text-white rounded-md hover:bg-slate-800 transition-colors"
              title="Refresh" aria-label="Refresh cameras"
            >
              <RefreshCw className={`w-4 h-4 ${isRefetching ? 'animate-spin' : ''}`} />
            </button>
            <button
              onClick={handleCreate}
              className="btn-icon btn-primary"
              title="New camera" aria-label="New camera"
            >
              <Plus className="w-4 h-4" />
            </button>
          </div>
        </div>
        
        <div className="flex-1 overflow-y-auto p-2 space-y-1">
          {cameras?.map((camera) => (
            <button
              type="button"
              key={camera.id}
              aria-current={selectedCamera?.id === camera.id ? 'true' : undefined}
              onClick={() => {
                setSelectedCamera(camera);
                setIsFormOpen(false);
              }}
              className={`w-full text-left px-3 py-2.5 rounded-md transition-colors duration-150 border ${
                selectedCamera?.id === camera.id
                  ? 'bg-slate-800 border-blue-500/60'
                  : 'bg-transparent border-transparent hover:bg-slate-800/60'
              }`}
            >
              <span className="flex items-start justify-between gap-2">
                <span className="text-[15px] font-medium text-slate-100 truncate">{camera.name}</span>
                <StatusPill tone={SEGMENT_STATUS_TONE[camera.status] ?? 'grey'} className="shrink-0">{humanize(camera.status)}</StatusPill>
              </span>
              <span className="mt-0.5 flex items-center gap-1 text-sm text-slate-400 truncate">
                <MapPin className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                {camera.location_name}
              </span>
            </button>
          ))}
          {(!cameras || cameras.length === 0) && (
            <div className="p-8 text-center text-slate-500">
              No cameras found.
            </div>
          )}
        </div>
      </div>

      {/* Detail/Form Pane */}
      <div className={`flex-1 overflow-y-auto ${!selectedCamera && !isFormOpen ? 'hidden md:block' : 'block'}`}>
        {isFormOpen ? (
          <div className="p-6 max-w-3xl mx-auto">
            <CameraForm
              initialData={pickedCamera || undefined}
              onSuccess={() => setIsFormOpen(false)}
              onCancel={() => setIsFormOpen(false)}
            />
          </div>
        ) : selectedCamera ? (
          <div className="h-full flex flex-col">
            <div className="p-6 border-b border-slate-800">
              <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-4 mb-5">
                <div className="min-w-0">
                  <h2 className="font-display text-2xl font-bold tracking-wide text-slate-50">{selectedCamera.name}</h2>
                  <p className="mt-1 text-slate-400 flex items-center gap-2">
                    <MapPin className="w-4 h-4" />
                    {selectedCamera.location_name}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => handleEdit(selectedCamera)}
                    className="btn btn-sm btn-secondary"
                  >
                    <Edit2 className="w-4 h-4" />
                    Edit
                  </button>
                  <button
                    onClick={() => setIsDeleting(selectedCamera)}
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
                  { label: 'Status', value: <StatusPill tone={SEGMENT_STATUS_TONE[selectedCamera.status] ?? 'grey'}>{humanize(selectedCamera.status)}</StatusPill> },
                  { label: 'Coordinates', value: `${selectedCamera.latitude.toFixed(4)}, ${selectedCamera.longitude.toFixed(4)}` },
                  { label: 'Description', value: selectedCamera.description || 'No description' },
                ]}
              />
            </div>

            <div className="flex-1 relative min-h-[300px]">
              <BaseMap 
                selectedSegmentId={null}
                onSegmentSelect={() => {}}
                camerasData={[selectedCamera]}
              />
            </div>
          </div>
        ) : (
          <div className="h-full grid place-items-center">
            <EmptyState icon={Camera} title="Pick a camera" hint="Its details and location open here, or add a new one with the + button." />
          </div>
        )}
      </div>

      <ConfirmDialog
        isOpen={!!isDeleting}
        title="Delete camera"
        message={`Are you sure you want to delete camera "${isDeleting?.name}"?\n\nIf this camera is currently assigned to active road segments, the operation will fail.`}
        confirmText="Delete"
        onConfirm={handleDelete}
        onCancel={() => setIsDeleting(null)}
        isLoading={deleteMutation.isPending}
      />
    </div>
  );
}
