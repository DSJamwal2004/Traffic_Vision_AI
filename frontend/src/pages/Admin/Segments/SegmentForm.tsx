import { useForm } from 'react-hook-form';
import { MapPin, AlertCircle } from 'lucide-react';
import type { SegmentCreate, SegmentRead } from '../../../api/models';
import { useCreateSegment, useUpdateSegment, useCameras } from '../../../api/queries';

interface SegmentFormProps {
  initialData?: SegmentRead;
  onSuccess: () => void;
  onCancel: () => void;
}

export function SegmentForm({ initialData, onSuccess, onCancel }: SegmentFormProps) {
  const isEditing = !!initialData;
  const createMutation = useCreateSegment();
  const updateMutation = useUpdateSegment();
  const { data: cameras } = useCameras();
  
  const { register, handleSubmit, formState: { errors }, reset, setError } = useForm<SegmentCreate>({
    defaultValues: {
      name: initialData?.name || '',
      start_point: initialData?.start_point || '',
      end_point: initialData?.end_point || '',
      start_latitude: initialData?.start_latitude || 0,
      start_longitude: initialData?.start_longitude || 0,
      end_latitude: initialData?.end_latitude || 0,
      end_longitude: initialData?.end_longitude || 0,
      length_km: initialData?.length_km || 1,
      speed_limit_kmh: initialData?.speed_limit_kmh || 60,
      camera_id: initialData?.camera_id || null,
      status: initialData?.status || 'ACTIVE',
    }
  });

  const onSubmit = async (data: SegmentCreate) => {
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
        <MapPin className="w-5 h-5 text-blue-500" />
        {isEditing ? 'Edit Segment' : 'Create New Segment'}
      </h2>

      {submitError && (
        <div className="mb-6 p-4 bg-red-500/10 border border-red-500/20 rounded-md flex items-start gap-3 text-red-400 text-sm">
          <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" />
          <div>
            <p className="font-medium">Failed to save segment</p>
            <p className="opacity-80">{(submitError as any).message || 'An unexpected error occurred'}</p>
          </div>
        </div>
      )}

      <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
        <div className="space-y-2">
          <label className="text-sm font-medium text-slate-300">Segment Name *</label>
          <input
            {...register('name', { required: 'Name is required', minLength: { value: 2, message: 'Minimum 2 characters' } })}
            className={`w-full bg-slate-950 border ${errors.name ? 'border-red-500' : 'border-slate-800'} rounded-md px-3 py-2 text-white focus:outline-none focus:ring-2 focus:ring-blue-500/50`}
            placeholder="e.g. NH-1 Sector 14 to Sector 18"
          />
          {errors.name && <p className="text-red-500 text-xs mt-1">{errors.name.message}</p>}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div className="space-y-2">
            <label className="text-sm font-medium text-slate-300">Start Point *</label>
            <input
              {...register('start_point', { required: 'Required' })}
              className={`w-full bg-slate-950 border ${errors.start_point ? 'border-red-500' : 'border-slate-800'} rounded-md px-3 py-2 text-white focus:outline-none`}
            />
            {errors.start_point && <p className="text-red-500 text-xs mt-1">{errors.start_point.message}</p>}
          </div>

          <div className="space-y-2">
            <label className="text-sm font-medium text-slate-300">End Point *</label>
            <input
              {...register('end_point', { required: 'Required' })}
              className={`w-full bg-slate-950 border ${errors.end_point ? 'border-red-500' : 'border-slate-800'} rounded-md px-3 py-2 text-white focus:outline-none`}
            />
            {errors.end_point && <p className="text-red-500 text-xs mt-1">{errors.end_point.message}</p>}
          </div>

          <div className="space-y-2">
            <label className="text-sm font-medium text-slate-300">Start Latitude *</label>
            <input
              type="number" step="any"
              {...register('start_latitude', { required: 'Required', min: -90, max: 90, valueAsNumber: true })}
              className={`w-full bg-slate-950 border ${errors.start_latitude ? 'border-red-500' : 'border-slate-800'} rounded-md px-3 py-2 text-white`}
            />
            {errors.start_latitude && <p className="text-red-500 text-xs mt-1">{errors.start_latitude.message}</p>}
          </div>

          <div className="space-y-2">
            <label className="text-sm font-medium text-slate-300">Start Longitude *</label>
            <input
              type="number" step="any"
              {...register('start_longitude', { required: 'Required', min: -180, max: 180, valueAsNumber: true })}
              className={`w-full bg-slate-950 border ${errors.start_longitude ? 'border-red-500' : 'border-slate-800'} rounded-md px-3 py-2 text-white`}
            />
            {errors.start_longitude && <p className="text-red-500 text-xs mt-1">{errors.start_longitude.message}</p>}
          </div>

          <div className="space-y-2">
            <label className="text-sm font-medium text-slate-300">End Latitude *</label>
            <input
              type="number" step="any"
              {...register('end_latitude', { required: 'Required', min: -90, max: 90, valueAsNumber: true })}
              className={`w-full bg-slate-950 border ${errors.end_latitude ? 'border-red-500' : 'border-slate-800'} rounded-md px-3 py-2 text-white`}
            />
            {errors.end_latitude && <p className="text-red-500 text-xs mt-1">{errors.end_latitude.message}</p>}
          </div>

          <div className="space-y-2">
            <label className="text-sm font-medium text-slate-300">End Longitude *</label>
            <input
              type="number" step="any"
              {...register('end_longitude', { required: 'Required', min: -180, max: 180, valueAsNumber: true })}
              className={`w-full bg-slate-950 border ${errors.end_longitude ? 'border-red-500' : 'border-slate-800'} rounded-md px-3 py-2 text-white`}
            />
            {errors.end_longitude && <p className="text-red-500 text-xs mt-1">{errors.end_longitude.message}</p>}
          </div>

          <div className="space-y-2">
            <label className="text-sm font-medium text-slate-300">Length (km) *</label>
            <input
              type="number" step="any"
              {...register('length_km', { required: 'Required', min: 0.1, valueAsNumber: true })}
              className={`w-full bg-slate-950 border ${errors.length_km ? 'border-red-500' : 'border-slate-800'} rounded-md px-3 py-2 text-white`}
            />
            {errors.length_km && <p className="text-red-500 text-xs mt-1">{errors.length_km.message}</p>}
          </div>

          <div className="space-y-2">
            <label className="text-sm font-medium text-slate-300">Speed Limit (km/h) *</label>
            <input
              type="number"
              {...register('speed_limit_kmh', { required: 'Required', min: 1, max: 300, valueAsNumber: true })}
              className={`w-full bg-slate-950 border ${errors.speed_limit_kmh ? 'border-red-500' : 'border-slate-800'} rounded-md px-3 py-2 text-white`}
            />
            {errors.speed_limit_kmh && <p className="text-red-500 text-xs mt-1">{errors.speed_limit_kmh.message}</p>}
          </div>

          <div className="space-y-2">
            <label className="text-sm font-medium text-slate-300">Associated Camera</label>
            <select
              {...register('camera_id')}
              className="w-full bg-slate-950 border border-slate-800 rounded-md px-3 py-2 text-white focus:outline-none appearance-none"
            >
              <option value="">None</option>
              {cameras?.map(cam => (
                <option key={cam.id} value={cam.id}>{cam.name} ({cam.status})</option>
              ))}
            </select>
          </div>

          <div className="space-y-2">
            <label className="text-sm font-medium text-slate-300">Status</label>
            <select
              {...register('status')}
              className="w-full bg-slate-950 border border-slate-800 rounded-md px-3 py-2 text-white focus:outline-none appearance-none"
            >
              <option value="ACTIVE">ACTIVE</option>
              <option value="INACTIVE">INACTIVE</option>
              <option value="MAINTENANCE">MAINTENANCE</option>
              <option value="CLOSED">CLOSED</option>
            </select>
          </div>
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
              isEditing ? 'Save Changes' : 'Create Segment'
            )}
          </button>
        </div>
      </form>
    </div>
  );
}
