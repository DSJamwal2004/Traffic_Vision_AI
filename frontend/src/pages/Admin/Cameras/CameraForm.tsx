import { useForm } from 'react-hook-form';
import { Camera, MapPin, AlertCircle } from 'lucide-react';
import type { CameraStatus, CameraRead } from '../../../api/models';
import { useCreateCamera, useUpdateCamera } from '../../../api/queries';

interface CameraFormProps {
  initialData?: CameraRead;
  onSuccess: () => void;
  onCancel: () => void;
}

type FormData = {
  name: string;
  location_name: string;
  latitude: number;
  longitude: number;
  status: CameraStatus;
  description: string;
};

export function CameraForm({ initialData, onSuccess, onCancel }: CameraFormProps) {
  const isEditing = !!initialData;
  const createMutation = useCreateCamera();
  const updateMutation = useUpdateCamera();
  
  const { register, handleSubmit, formState: { errors }, reset, setError } = useForm<FormData>({
    defaultValues: {
      name: initialData?.name || '',
      location_name: initialData?.location_name || '',
      latitude: initialData?.latitude || 0,
      longitude: initialData?.longitude || 0,
      status: initialData?.status || 'ACTIVE',
      description: initialData?.description || '',
    }
  });

  const onSubmit = async (data: FormData) => {
    try {
      if (isEditing) {
        await updateMutation.mutateAsync({ id: initialData.id, data });
      } else {
        await createMutation.mutateAsync(data);
      }
      reset();
      onSuccess();
    } catch (err: any) {
      if (err.response?.status === 422 && err.response.data?.detail) {
        const details = err.response.data.detail;
        if (Array.isArray(details)) {
          details.forEach(detail => {
            const field = detail.loc?.[detail.loc.length - 1];
            if (field) {
              setError(field as any, { message: detail.msg });
            }
          });
        }
      }
    }
  };

  const isPending = createMutation.isPending || updateMutation.isPending;
  const submitError = createMutation.error || updateMutation.error;

  return (
    <div className="bg-slate-900 border border-slate-800 rounded-lg p-6">
      <h2 className="text-lg font-bold text-white mb-6 flex items-center gap-2">
        <Camera className="w-5 h-5 text-blue-500" />
        {isEditing ? 'Edit Camera' : 'Create New Camera'}
      </h2>

      {submitError && (
        <div className="mb-6 p-4 bg-red-500/10 border border-red-500/20 rounded-md flex items-start gap-3 text-red-400 text-sm">
          <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" />
          <div>
            <p className="font-medium">Failed to save camera</p>
            <p className="opacity-80">{(submitError as any).message || 'An unexpected error occurred'}</p>
          </div>
        </div>
      )}

      <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div className="space-y-2">
            <label className="text-sm font-medium text-slate-300">Camera Name *</label>
            <input
              {...register('name', { required: 'Name is required', minLength: { value: 2, message: 'Minimum 2 characters' } })}
              className={`w-full bg-slate-950 border ${errors.name ? 'border-red-500' : 'border-slate-800'} rounded-md px-3 py-2 text-white focus:outline-none focus:ring-2 focus:ring-blue-500/50`}
              placeholder="e.g. Highway 1 North Camera"
            />
            {errors.name && <p className="text-red-500 text-xs mt-1">{errors.name.message}</p>}
          </div>

          <div className="space-y-2">
            <label className="text-sm font-medium text-slate-300">Location Name *</label>
            <input
              {...register('location_name', { required: 'Location is required', minLength: { value: 2, message: 'Minimum 2 characters' } })}
              className={`w-full bg-slate-950 border ${errors.location_name ? 'border-red-500' : 'border-slate-800'} rounded-md px-3 py-2 text-white focus:outline-none focus:ring-2 focus:ring-blue-500/50`}
              placeholder="e.g. NH-1 near Toll Plaza 3"
            />
            {errors.location_name && <p className="text-red-500 text-xs mt-1">{errors.location_name.message}</p>}
          </div>

          <div className="space-y-2">
            <label className="text-sm font-medium text-slate-300">Latitude *</label>
            <div className="relative">
              <MapPin className="absolute left-3 top-2.5 w-4 h-4 text-slate-500" />
              <input
                type="number"
                step="any"
                {...register('latitude', { 
                  required: 'Latitude is required',
                  min: { value: -90, message: 'Must be >= -90' },
                  max: { value: 90, message: 'Must be <= 90' },
                  valueAsNumber: true
                })}
                className={`w-full bg-slate-950 border ${errors.latitude ? 'border-red-500' : 'border-slate-800'} rounded-md pl-9 pr-3 py-2 text-white focus:outline-none focus:ring-2 focus:ring-blue-500/50`}
              />
            </div>
            {errors.latitude && <p className="text-red-500 text-xs mt-1">{errors.latitude.message}</p>}
          </div>

          <div className="space-y-2">
            <label className="text-sm font-medium text-slate-300">Longitude *</label>
            <div className="relative">
              <MapPin className="absolute left-3 top-2.5 w-4 h-4 text-slate-500" />
              <input
                type="number"
                step="any"
                {...register('longitude', { 
                  required: 'Longitude is required',
                  min: { value: -180, message: 'Must be >= -180' },
                  max: { value: 180, message: 'Must be <= 180' },
                  valueAsNumber: true
                })}
                className={`w-full bg-slate-950 border ${errors.longitude ? 'border-red-500' : 'border-slate-800'} rounded-md pl-9 pr-3 py-2 text-white focus:outline-none focus:ring-2 focus:ring-blue-500/50`}
              />
            </div>
            {errors.longitude && <p className="text-red-500 text-xs mt-1">{errors.longitude.message}</p>}
          </div>

          <div className="space-y-2">
            <label className="text-sm font-medium text-slate-300">Status</label>
            <select
              {...register('status')}
              className="w-full bg-slate-950 border border-slate-800 rounded-md px-3 py-2 text-white focus:outline-none focus:ring-2 focus:ring-blue-500/50 appearance-none"
            >
              <option value="ACTIVE">ACTIVE</option>
              <option value="INACTIVE">INACTIVE</option>
              <option value="MAINTENANCE">MAINTENANCE</option>
              <option value="OFFLINE">OFFLINE</option>
            </select>
          </div>
        </div>

        <div className="space-y-2">
          <label className="text-sm font-medium text-slate-300">Description</label>
          <textarea
            {...register('description', { maxLength: { value: 500, message: 'Max 500 characters' } })}
            className={`w-full bg-slate-950 border ${errors.description ? 'border-red-500' : 'border-slate-800'} rounded-md px-3 py-2 text-white focus:outline-none focus:ring-2 focus:ring-blue-500/50 min-h-[100px]`}
            placeholder="Optional notes about the camera..."
          />
          {errors.description && <p className="text-red-500 text-xs mt-1">{errors.description.message}</p>}
        </div>

        <div className="flex items-center justify-end gap-3 pt-4 border-t border-slate-800">
          <button
            type="button"
            onClick={onCancel}
            disabled={isPending}
            className="px-4 py-2 text-sm font-medium text-slate-300 hover:text-white transition-colors disabled:opacity-50"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={isPending}
            className="px-4 py-2 text-sm font-medium text-white bg-blue-600 hover:bg-blue-700 rounded-md transition-colors disabled:opacity-50 flex items-center justify-center min-w-[120px]"
          >
            {isPending ? (
              <div className="w-5 h-5 border-2 border-white/20 border-t-white rounded-full animate-spin" />
            ) : (
              isEditing ? 'Save Changes' : 'Create Camera'
            )}
          </button>
        </div>
      </form>
    </div>
  );
}
