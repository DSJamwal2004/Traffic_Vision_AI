import { useForm } from 'react-hook-form';
import { Camera, MapPin, AlertCircle } from 'lucide-react';
import type { CameraStatus, CameraRead } from '../../../api/models';
import { useCreateCamera, useUpdateCamera } from '../../../api/queries';
import { fieldErrorsFrom } from '../../../api/errors';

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
    } catch (err: unknown) {
      // Show backend field errors next to their inputs (422 { errors: [{ field, message }] }).
      fieldErrorsFrom(err).forEach(({ field, message }) => setError(field as any, { message }));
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
            <label htmlFor="cameraform-camera-name" className="field-label">Camera Name *</label>
            <input id="cameraform-camera-name"
              {...register('name', { required: 'Name is required', minLength: { value: 2, message: 'Minimum 2 characters' } })}
              className={`field ${errors.name ? "field-error" : ""}`}
              placeholder="e.g. Highway 1 North Camera"
            />
            {errors.name && <p className="text-red-500 text-xs mt-1">{errors.name.message}</p>}
          </div>

          <div className="space-y-2">
            <label htmlFor="cameraform-location-name" className="field-label">Location Name *</label>
            <input id="cameraform-location-name"
              {...register('location_name', { required: 'Location is required', minLength: { value: 2, message: 'Minimum 2 characters' } })}
              className={`field ${errors.location_name ? "field-error" : ""}`}
              placeholder="e.g. NH-1 near Toll Plaza 3"
            />
            {errors.location_name && <p className="text-red-500 text-xs mt-1">{errors.location_name.message}</p>}
          </div>

          <div className="space-y-2">
            <label htmlFor="cameraform-latitude" className="field-label">Latitude *</label>
            <div className="relative">
              <MapPin className="absolute left-3 top-2.5 w-4 h-4 text-slate-500" />
              <input id="cameraform-latitude"
                type="number"
                step="any"
                {...register('latitude', { 
                  required: 'Latitude is required',
                  min: { value: -90, message: 'Must be >= -90' },
                  max: { value: 90, message: 'Must be <= 90' },
                  valueAsNumber: true
                })}
                className={`field pl-9 ${errors.latitude ? "field-error" : ""}`}
              />
            </div>
            {errors.latitude && <p className="text-red-500 text-xs mt-1">{errors.latitude.message}</p>}
          </div>

          <div className="space-y-2">
            <label htmlFor="cameraform-longitude" className="field-label">Longitude *</label>
            <div className="relative">
              <MapPin className="absolute left-3 top-2.5 w-4 h-4 text-slate-500" />
              <input id="cameraform-longitude"
                type="number"
                step="any"
                {...register('longitude', { 
                  required: 'Longitude is required',
                  min: { value: -180, message: 'Must be >= -180' },
                  max: { value: 180, message: 'Must be <= 180' },
                  valueAsNumber: true
                })}
                className={`field pl-9 ${errors.longitude ? "field-error" : ""}`}
              />
            </div>
            {errors.longitude && <p className="text-red-500 text-xs mt-1">{errors.longitude.message}</p>}
          </div>

          <div className="space-y-2">
            <label htmlFor="cameraform-status" className="field-label">Status</label>
            <select id="cameraform-status"
              {...register('status')}
              className="field"
            >
              <option value="ACTIVE">Active</option>
              <option value="INACTIVE">Inactive</option>
              <option value="MAINTENANCE">Maintenance</option>
              <option value="OFFLINE">Offline</option>
            </select>
          </div>
        </div>

        <div className="space-y-2">
          <label htmlFor="cameraform-description" className="field-label">Description</label>
          <textarea id="cameraform-description"
            {...register('description', { maxLength: { value: 500, message: 'Max 500 characters' } })}
            className={`field ${errors.description ? "field-error" : ""}`}
            placeholder="Optional notes about the camera..."
          />
          {errors.description && <p className="text-red-500 text-xs mt-1">{errors.description.message}</p>}
        </div>

        <div className="flex items-center justify-end gap-3 pt-4 border-t border-slate-800">
          <button
            type="button"
            onClick={onCancel}
            disabled={isPending}
            className="btn btn-ghost"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={isPending}
            className="btn btn-primary min-w-[120px]"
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
