import { useForm } from 'react-hook-form';
import { MapPin, AlertCircle } from 'lucide-react';
import type { SegmentCreate, SegmentRead } from '../../../api/models';
import { useCreateSegment, useUpdateSegment, useCameras } from '../../../api/queries';
import { fieldErrorsFrom } from '../../../api/errors';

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
          <label htmlFor="segmentform-segment-name" className="field-label">Segment Name *</label>
          <input id="segmentform-segment-name"
            {...register('name', { required: 'Name is required', minLength: { value: 2, message: 'Minimum 2 characters' } })}
            className={`field ${errors.name ? "field-error" : ""}`}
            placeholder="e.g. NH-1 Sector 14 to Sector 18"
          />
          {errors.name && <p className="text-red-500 text-xs mt-1">{errors.name.message}</p>}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div className="space-y-2">
            <label htmlFor="segmentform-start-point" className="field-label">Start Point *</label>
            <input id="segmentform-start-point"
              {...register('start_point', { required: 'Required' })}
              className={`field ${errors.start_point ? "field-error" : ""}`}
            />
            {errors.start_point && <p className="text-red-500 text-xs mt-1">{errors.start_point.message}</p>}
          </div>

          <div className="space-y-2">
            <label htmlFor="segmentform-end-point" className="field-label">End Point *</label>
            <input id="segmentform-end-point"
              {...register('end_point', { required: 'Required' })}
              className={`field ${errors.end_point ? "field-error" : ""}`}
            />
            {errors.end_point && <p className="text-red-500 text-xs mt-1">{errors.end_point.message}</p>}
          </div>

          <div className="space-y-2">
            <label htmlFor="segmentform-start-latitude" className="field-label">Start Latitude *</label>
            <input id="segmentform-start-latitude"
              type="number" step="any"
              {...register('start_latitude', { required: 'Required', min: -90, max: 90, valueAsNumber: true })}
              className={`field ${errors.start_latitude ? "field-error" : ""}`}
            />
            {errors.start_latitude && <p className="text-red-500 text-xs mt-1">{errors.start_latitude.message}</p>}
          </div>

          <div className="space-y-2">
            <label htmlFor="segmentform-start-longitude" className="field-label">Start Longitude *</label>
            <input id="segmentform-start-longitude"
              type="number" step="any"
              {...register('start_longitude', { required: 'Required', min: -180, max: 180, valueAsNumber: true })}
              className={`field ${errors.start_longitude ? "field-error" : ""}`}
            />
            {errors.start_longitude && <p className="text-red-500 text-xs mt-1">{errors.start_longitude.message}</p>}
          </div>

          <div className="space-y-2">
            <label htmlFor="segmentform-end-latitude" className="field-label">End Latitude *</label>
            <input id="segmentform-end-latitude"
              type="number" step="any"
              {...register('end_latitude', { required: 'Required', min: -90, max: 90, valueAsNumber: true })}
              className={`field ${errors.end_latitude ? "field-error" : ""}`}
            />
            {errors.end_latitude && <p className="text-red-500 text-xs mt-1">{errors.end_latitude.message}</p>}
          </div>

          <div className="space-y-2">
            <label htmlFor="segmentform-end-longitude" className="field-label">End Longitude *</label>
            <input id="segmentform-end-longitude"
              type="number" step="any"
              {...register('end_longitude', { required: 'Required', min: -180, max: 180, valueAsNumber: true })}
              className={`field ${errors.end_longitude ? "field-error" : ""}`}
            />
            {errors.end_longitude && <p className="text-red-500 text-xs mt-1">{errors.end_longitude.message}</p>}
          </div>

          <div className="space-y-2">
            <label htmlFor="segmentform-length-km" className="field-label">Length (km) *</label>
            <input id="segmentform-length-km"
              type="number" step="any"
              {...register('length_km', { required: 'Required', min: 0.1, valueAsNumber: true })}
              className={`field ${errors.length_km ? "field-error" : ""}`}
            />
            {errors.length_km && <p className="text-red-500 text-xs mt-1">{errors.length_km.message}</p>}
          </div>

          <div className="space-y-2">
            <label htmlFor="segmentform-speed-limit-km-h" className="field-label">Speed Limit (km/h) *</label>
            <input id="segmentform-speed-limit-km-h"
              type="number"
              {...register('speed_limit_kmh', { required: 'Required', min: 1, max: 300, valueAsNumber: true })}
              className={`field ${errors.speed_limit_kmh ? "field-error" : ""}`}
            />
            {errors.speed_limit_kmh && <p className="text-red-500 text-xs mt-1">{errors.speed_limit_kmh.message}</p>}
          </div>

          <div className="space-y-2">
            <label htmlFor="segmentform-associated-camera" className="field-label">Associated Camera</label>
            <select id="segmentform-associated-camera"
              {...register('camera_id')}
              className="field"
            >
              <option value="">None</option>
              {cameras?.map(cam => (
                <option key={cam.id} value={cam.id}>{cam.name}{cam.status !== 'ACTIVE' ? ` (${cam.status.toLowerCase()})` : ''}</option>
              ))}
            </select>
          </div>

          <div className="space-y-2">
            <label htmlFor="segmentform-status" className="field-label">Status</label>
            <select id="segmentform-status"
              {...register('status')}
              className="field"
            >
              <option value="ACTIVE">Active</option>
              <option value="INACTIVE">Inactive</option>
              <option value="UNDER_MAINTENANCE">Under maintenance</option>
              <option value="CLOSED">Closed</option>
            </select>
          </div>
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
              isEditing ? 'Save Changes' : 'Create Segment'
            )}
          </button>
        </div>
      </form>
    </div>
  );
}
