import { useState } from 'react';
import { useAlert, useResolveAlert, useDismissAlert, useDeleteAlert, useSegment } from '../../api/queries';
import { useAuth } from '../../contexts/AuthContext';
import { Spinner } from '../../components/ui/Spinner';
import { ConfirmDialog } from '../../components/ui/ConfirmDialog';
import { BaseMap } from '../../components/ui/Map/BaseMap';
import { Clock, MapPin, ExternalLink, CheckCircle, XCircle, Trash2 } from 'lucide-react';
import { Link, useNavigate } from 'react-router-dom';

interface Props {
  alertId: string;
}

export function AlertDetail({ alertId }: Props) {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [showConfirmDelete, setShowConfirmDelete] = useState(false);
  
  const { data: alert, isLoading, isError, refetch } = useAlert(alertId);
  const { data: segment } = useSegment(alert?.segment_id || null);
  
  const { mutate: resolveAlert, isPending: isResolving } = useResolveAlert();
  const { mutate: dismissAlert, isPending: isDismissing } = useDismissAlert();
  const { mutate: deleteAlert, isPending: isDeleting } = useDeleteAlert();

  if (isLoading) {
    return (
      <div className="flex h-full items-center justify-center bg-slate-900 border border-slate-800 rounded-lg">
        <Spinner size={32} />
      </div>
    );
  }

  if (isError || !alert) {
    return (
      <div className="flex flex-col h-full items-center justify-center bg-slate-900 border border-slate-800 rounded-lg text-slate-400 p-6 text-center">
        <p className="text-base font-semibold text-slate-300 mb-2">Alert not found or unavailable.</p>
        <p className="text-xs text-slate-500 mb-4 max-w-xs">The requested alert ID may be invalid, deleted, or inaccessible.</p>
        <div className="flex items-center gap-3">
          <button 
            onClick={() => refetch()}
            className="px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-medium rounded transition-colors"
          >
            Retry
          </button>
          <button 
            onClick={() => navigate('/alerts')}
            className="px-3 py-1.5 bg-blue-600/20 hover:bg-blue-600/30 text-blue-400 text-xs font-medium rounded transition-colors"
          >
            View All Alerts
          </button>
        </div>
      </div>
    );
  }

  const isControllerOrAdmin = user?.role === 'ADMIN' || user?.role === 'TRAFFIC_CONTROLLER';
  const isAdmin = user?.role === 'ADMIN';
  const isActive = alert.status === 'ACTIVE';

  const handleDelete = () => {
    deleteAlert(alert.id, {
      onSuccess: () => {
        setShowConfirmDelete(false);
        navigate('/alerts');
      }
    });
  };

  // Map Data for BaseMap
  const mapData = segment ? [{
    segment_id: segment.id,
    congestion_level: alert.alert_type === 'CONGESTION' ? alert.severity : 'UNKNOWN',
    vehicle_count: 0,
    average_speed_kmh: segment.speed_limit_kmh,
    recorded_at: alert.created_at,
    start_latitude: segment.start_latitude,
    start_longitude: segment.start_longitude,
    end_latitude: segment.end_latitude,
    end_longitude: segment.end_longitude
  } as any] : [];

  return (
    <div className="h-full flex flex-col bg-slate-900 border border-slate-800 rounded-lg overflow-hidden">
      
      {/* Header Info */}
      <div className="p-6 border-b border-slate-800 flex flex-col md:flex-row md:items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-3 mb-2">
            <span className={`px-2.5 py-1 text-xs font-bold uppercase tracking-wider rounded border
              ${alert.status === 'ACTIVE' ? 'text-red-400 bg-red-900/30 border-red-500/20' : 
                alert.status === 'RESOLVED' ? 'text-green-400 bg-green-900/30 border-green-500/20' : 
                'text-slate-400 bg-slate-800 border-slate-700'}`
            }>
              {alert.status}
            </span>
            <span className="text-xs font-medium text-slate-400 bg-slate-950 px-2 py-1 rounded border border-slate-800">
              {alert.alert_type.replace('_', ' ')}
            </span>
            <span className="text-xs font-medium text-slate-400 bg-slate-950 px-2 py-1 rounded border border-slate-800">
              Severity: {alert.severity}
            </span>
          </div>
          <h2 className="text-xl font-bold text-slate-100 mt-2">{alert.title}</h2>
          
          <div className="flex flex-wrap items-center gap-x-6 gap-y-2 mt-4 text-xs text-slate-400">
            <div className="flex items-center gap-1.5">
              <Clock className="w-4 h-4" />
              <span>Created: {new Date(alert.created_at).toLocaleString()}</span>
            </div>
            {alert.resolved_at && (
              <div className="flex items-center gap-1.5">
                <CheckCircle className="w-4 h-4 text-green-500" />
                <span>Resolved: {new Date(alert.resolved_at).toLocaleString()}</span>
              </div>
            )}
            {alert.updated_at !== alert.created_at && !alert.resolved_at && (
              <div className="flex items-center gap-1.5">
                <Clock className="w-4 h-4" />
                <span>Updated: {new Date(alert.updated_at).toLocaleString()}</span>
              </div>
            )}
          </div>
        </div>
        
        {/* Actions */}
        <div className="flex gap-2">
          {isControllerOrAdmin && isActive && (
            <>
              <button
                onClick={() => resolveAlert(alert.id)}
                disabled={isResolving || isDismissing}
                className="flex items-center gap-1.5 px-3 py-1.5 bg-green-600/20 hover:bg-green-600/30 text-green-400 border border-green-500/30 rounded text-sm font-medium transition-colors"
              >
                {isResolving ? <Spinner size={14} /> : <CheckCircle className="w-4 h-4" />}
                Resolve
              </button>
              <button
                onClick={() => dismissAlert(alert.id)}
                disabled={isResolving || isDismissing}
                className="flex items-center gap-1.5 px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-300 border border-slate-700 rounded text-sm font-medium transition-colors"
              >
                {isDismissing ? <Spinner size={14} /> : <XCircle className="w-4 h-4" />}
                Dismiss
              </button>
            </>
          )}
          {isAdmin && (
            <button
              onClick={() => setShowConfirmDelete(true)}
              disabled={isDeleting}
              className="flex items-center gap-1.5 px-3 py-1.5 bg-red-900/20 hover:bg-red-900/40 text-red-400 border border-red-500/30 rounded text-sm font-medium transition-colors"
            >
              {isDeleting ? <Spinner size={14} /> : <Trash2 className="w-4 h-4" />}
              Delete
            </button>
          )}
        </div>
      </div>

      <div className="flex-1 overflow-y-auto">
        <div className="p-6">
          <h3 className="text-sm font-semibold text-slate-200 mb-2">Description</h3>
          <p className="text-sm text-slate-400 leading-relaxed bg-slate-950/50 p-4 rounded-lg border border-slate-800/50 whitespace-pre-wrap">
            {alert.description || 'No description provided.'}
          </p>

          <h3 className="text-sm font-semibold text-slate-200 mt-8 mb-4">Location Context</h3>
          
          {segment ? (
            <div className="space-y-4">
              <div className="flex items-center justify-between bg-slate-950 p-3 rounded border border-slate-800">
                <div className="flex items-center gap-3">
                  <MapPin className="w-5 h-5 text-blue-400" />
                  <div>
                    <div className="font-medium text-slate-200 text-sm">{segment.name}</div>
                    <div className="text-xs text-slate-500">{segment.start_point} to {segment.end_point}</div>
                  </div>
                </div>
                <Link 
                  to={`/traffic?segment=${segment.id}`}
                  className="flex items-center gap-1.5 text-xs font-medium text-blue-400 hover:text-blue-300 transition-colors"
                >
                  View in Traffic Explorer <ExternalLink className="w-3.5 h-3.5" />
                </Link>
              </div>
              
              {/* Contextual Map */}
              <div className="h-64 rounded-lg border border-slate-800 overflow-hidden relative">
                <BaseMap 
                  heatmapData={mapData} 
                  selectedSegmentId={segment.id}
                  onSegmentSelect={() => {}}
                />
              </div>
            </div>
          ) : (
            <div className="bg-slate-950 p-4 rounded border border-slate-800 text-sm text-slate-500 flex items-center justify-center">
              Location details unavailable.
            </div>
          )}
        </div>
      </div>

      <ConfirmDialog 
        isOpen={showConfirmDelete}
        title="Delete Alert"
        message={`Are you sure you want to permanently delete "${alert.title}"? This action cannot be undone.`}
        confirmText="Delete"
        onConfirm={handleDelete}
        onCancel={() => setShowConfirmDelete(false)}
        isLoading={isDeleting}
      />
    </div>
  );
}
