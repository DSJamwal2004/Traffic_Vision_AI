import { useForm } from 'react-hook-form';
import { Route as RouteIcon, AlertCircle } from 'lucide-react';
import type { RouteRead } from '../../../api/models';
import { useCreateRoute, useUpdateRoute } from '../../../api/queries';

interface RouteFormProps {
  initialData?: RouteRead;
  onSuccess: () => void;
  onCancel: () => void;
}

type FormData = {
  name: string;
  origin_name: string;
  destination_name: string;
  total_distance_km: number;
  is_active: boolean;
};

export function RouteForm({ initialData, onSuccess, onCancel }: RouteFormProps) {
  const isEditing = !!initialData;
  const createMutation = useCreateRoute();
  const updateMutation = useUpdateRoute();
  
  const { register, handleSubmit, formState: { errors }, reset, setError } = useForm<FormData>({
    defaultValues: {
      name: initialData?.name || '',
      origin_name: initialData?.origin_name || '',
      destination_name: initialData?.destination_name || '',
      total_distance_km: initialData?.total_distance_km || 1,
      is_active: initialData?.is_active ?? true,
    }
  });

  const onSubmit = async (data: FormData) => {
    try {
      if (isEditing) {
        await updateMutation.mutateAsync({ id: initialData.id, data });
      } else {
        // create doesn't take is_active according to schema
        const { is_active, ...createData } = data;
        await createMutation.mutateAsync(createData);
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
        <RouteIcon className="w-5 h-5 text-blue-500" />
        {isEditing ? 'Edit Route' : 'Create New Route'}
      </h2>

      {submitError && (
        <div className="mb-6 p-4 bg-red-500/10 border border-red-500/20 rounded-md flex items-start gap-3 text-red-400 text-sm">
          <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" />
          <div>
            <p className="font-medium">Failed to save route</p>
            <p className="opacity-80">{(submitError as any).message || 'An unexpected error occurred'}</p>
          </div>
        </div>
      )}

      <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
        <div className="space-y-2">
          <label className="text-sm font-medium text-slate-300">Route Name *</label>
          <input
            {...register('name', { required: 'Name is required', minLength: { value: 2, message: 'Minimum 2 characters' } })}
            className={`w-full bg-slate-950 border ${errors.name ? 'border-red-500' : 'border-slate-800'} rounded-md px-3 py-2 text-white focus:outline-none focus:ring-2 focus:ring-blue-500/50`}
            placeholder="e.g. Northern Commute"
          />
          {errors.name && <p className="text-red-500 text-xs mt-1">{errors.name.message}</p>}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div className="space-y-2">
            <label className="text-sm font-medium text-slate-300">Origin Name *</label>
            <input
              {...register('origin_name', { required: 'Required' })}
              className={`w-full bg-slate-950 border ${errors.origin_name ? 'border-red-500' : 'border-slate-800'} rounded-md px-3 py-2 text-white focus:outline-none focus:ring-2 focus:ring-blue-500/50`}
              placeholder="e.g. Suburbia"
            />
            {errors.origin_name && <p className="text-red-500 text-xs mt-1">{errors.origin_name.message}</p>}
          </div>

          <div className="space-y-2">
            <label className="text-sm font-medium text-slate-300">Destination Name *</label>
            <input
              {...register('destination_name', { required: 'Required' })}
              className={`w-full bg-slate-950 border ${errors.destination_name ? 'border-red-500' : 'border-slate-800'} rounded-md px-3 py-2 text-white focus:outline-none focus:ring-2 focus:ring-blue-500/50`}
              placeholder="e.g. Downtown"
            />
            {errors.destination_name && <p className="text-red-500 text-xs mt-1">{errors.destination_name.message}</p>}
          </div>

          <div className="space-y-2">
            <label className="text-sm font-medium text-slate-300">Total Distance (km) *</label>
            <input
              type="number" step="any"
              {...register('total_distance_km', { required: 'Required', min: 0.1, valueAsNumber: true })}
              className={`w-full bg-slate-950 border ${errors.total_distance_km ? 'border-red-500' : 'border-slate-800'} rounded-md px-3 py-2 text-white`}
            />
            {errors.total_distance_km && <p className="text-red-500 text-xs mt-1">{errors.total_distance_km.message}</p>}
          </div>

          {isEditing && (
            <div className="space-y-2">
              <label className="text-sm font-medium text-slate-300 flex items-center h-full gap-2 mt-8">
                <input
                  type="checkbox"
                  {...register('is_active')}
                  className="w-4 h-4 bg-slate-950 border-slate-800 rounded focus:ring-blue-500 focus:ring-2 accent-blue-500"
                />
                Active Route
              </label>
            </div>
          )}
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
              isEditing ? 'Save Changes' : 'Create Route'
            )}
          </button>
        </div>
      </form>
    </div>
  );
}
