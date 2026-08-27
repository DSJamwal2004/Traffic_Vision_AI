import { useState } from 'react';
import { Camera, Edit2, Trash2, Plus, RefreshCw, AlertTriangle, MapPin } from 'lucide-react';
import { useCameras, useDeleteCamera } from '../../../api/queries';
import type { CameraRead } from '../../../api/models';
import { BaseMap } from '../../../components/ui/Map/BaseMap';

import { CameraForm } from './CameraForm';
import { ConfirmDialog } from '../../../components/ui/ConfirmDialog';

export function CameraManager() {
  const { data: cameras, isLoading, error, refetch, isRefetching } = useCameras();
  const deleteMutation = useDeleteCamera();

  const [selectedCamera, setSelectedCamera] = useState<CameraRead | null>(null);
  const [isFormOpen, setIsFormOpen] = useState(false);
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
          <h2 className="text-lg font-semibold text-white mb-2">Error Loading Cameras</h2>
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
            <Camera className="w-5 h-5 text-blue-500" />
            Cameras ({cameras?.length || 0})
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
              title="New Camera"
            >
              <Plus className="w-4 h-4" />
            </button>
          </div>
        </div>
        
        <div className="flex-1 overflow-y-auto p-2 space-y-1">
          {cameras?.map((camera) => (
            <div
              key={camera.id}
              onClick={() => {
                setSelectedCamera(camera);
                setIsFormOpen(false);
              }}
              className={`p-3 rounded-md cursor-pointer transition-colors border ${
                selectedCamera?.id === camera.id
                  ? 'bg-slate-800/80 border-blue-500/50'
                  : 'bg-transparent border-transparent hover:bg-slate-800/50'
              }`}
            >
              <div className="flex items-start justify-between mb-1">
                <h3 className="text-sm font-medium text-white truncate pr-2">{camera.name}</h3>
                <span className={`text-[10px] px-1.5 py-0.5 rounded-full font-medium whitespace-nowrap ${
                  camera.status === 'ACTIVE' ? 'bg-emerald-500/10 text-emerald-400' :
                  camera.status === 'INACTIVE' ? 'bg-slate-500/10 text-slate-400' :
                  camera.status === 'MAINTENANCE' ? 'bg-yellow-500/10 text-yellow-400' :
                  'bg-red-500/10 text-red-400'
                }`}>
                  {camera.status}
                </span>
              </div>
              <p className="text-xs text-slate-400 truncate flex items-center gap-1">
                <MapPin className="w-3 h-3" />
                {camera.location_name}
              </p>
            </div>
          ))}
          {(!cameras || cameras.length === 0) && (
            <div className="p-8 text-center text-slate-500">
              No cameras found.
            </div>
          )}
        </div>
      </div>

      {/* Detail/Form Pane */}
      <div className={`flex-1 bg-slate-950 overflow-y-auto ${!selectedCamera && !isFormOpen ? 'hidden md:block' : 'block'}`}>
        {isFormOpen ? (
          <div className="p-6 max-w-3xl mx-auto">
            <CameraForm
              initialData={selectedCamera || undefined}
              onSuccess={() => setIsFormOpen(false)}
              onCancel={() => setIsFormOpen(false)}
            />
          </div>
        ) : selectedCamera ? (
          <div className="h-full flex flex-col">
            <div className="p-6 border-b border-slate-800 bg-slate-900/30">
              <div className="flex items-start justify-between mb-4">
                <div>
                  <h2 className="text-2xl font-bold text-white mb-1">{selectedCamera.name}</h2>
                  <p className="text-slate-400 flex items-center gap-2">
                    <MapPin className="w-4 h-4" />
                    {selectedCamera.location_name}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => handleEdit(selectedCamera)}
                    className="flex items-center gap-2 px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-white rounded-md transition-colors text-sm font-medium"
                  >
                    <Edit2 className="w-4 h-4" />
                    Edit
                  </button>
                  <button
                    onClick={() => setIsDeleting(selectedCamera)}
                    className="flex items-center gap-2 px-3 py-1.5 bg-red-500/10 hover:bg-red-500/20 text-red-400 rounded-md transition-colors text-sm font-medium"
                  >
                    <Trash2 className="w-4 h-4" />
                    Delete
                  </button>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4 mt-6">
                <div className="bg-slate-900 rounded-md p-3 border border-slate-800">
                  <p className="text-xs text-slate-500 mb-1">Status</p>
                  <p className="text-sm font-medium text-white">{selectedCamera.status}</p>
                </div>
                <div className="bg-slate-900 rounded-md p-3 border border-slate-800">
                  <p className="text-xs text-slate-500 mb-1">Coordinates</p>
                  <p className="text-sm font-medium text-white">{selectedCamera.latitude.toFixed(4)}, {selectedCamera.longitude.toFixed(4)}</p>
                </div>
                <div className="bg-slate-900 rounded-md p-3 border border-slate-800 col-span-2">
                  <p className="text-xs text-slate-500 mb-1">Description</p>
                  <p className="text-sm text-slate-300">{selectedCamera.description || 'No description provided.'}</p>
                </div>
              </div>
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
          <div className="h-full flex items-center justify-center text-slate-500">
            <div className="text-center">
              <Camera className="w-12 h-12 mx-auto mb-4 opacity-20" />
              <p>Select a camera to view details or create a new one.</p>
            </div>
          </div>
        )}
      </div>

      <ConfirmDialog
        isOpen={!!isDeleting}
        title="Delete Camera"
        message={`Are you sure you want to delete camera "${isDeleting?.name}"?\n\nIf this camera is currently assigned to active road segments, the operation will fail.`}
        confirmText="Delete"
        onConfirm={handleDelete}
        onCancel={() => setIsDeleting(null)}
        isLoading={deleteMutation.isPending}
      />
    </div>
  );
}
