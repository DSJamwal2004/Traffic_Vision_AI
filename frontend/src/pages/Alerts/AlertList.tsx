import type { AlertRead } from '../../api/models';
import { Spinner } from '../../components/ui/Spinner';
import { AlertCircle, AlertTriangle, Info, MapPin } from 'lucide-react';

interface Props {
  alerts: AlertRead[] | undefined;
  isLoading: boolean;
  selectedAlertId: string | null;
  onSelect: (id: string) => void;
}

export function AlertList({ alerts, isLoading, selectedAlertId, onSelect }: Props) {
  if (isLoading) {
    return (
      <div className="flex justify-center p-8">
        <Spinner size={32} />
      </div>
    );
  }

  if (!alerts || alerts.length === 0) {
    return (
      <div className="text-center p-8 text-slate-400">
        No alerts match the current filters.
      </div>
    );
  }

  const getSeverityIcon = (severity: string) => {
    switch (severity) {
      case 'CRITICAL': return <AlertTriangle className="w-5 h-5 text-red-500" />;
      case 'HIGH': return <AlertTriangle className="w-5 h-5 text-orange-500" />;
      case 'MEDIUM': return <AlertCircle className="w-5 h-5 text-yellow-500" />;
      default: return <Info className="w-5 h-5 text-blue-400" />;
    }
  };

  const getSeverityColor = (severity: string) => {
    switch (severity) {
      case 'CRITICAL': return 'border-red-500/50 bg-red-950/20';
      case 'HIGH': return 'border-orange-500/50 bg-orange-950/20';
      case 'MEDIUM': return 'border-yellow-500/50 bg-yellow-950/20';
      default: return 'border-blue-500/50 bg-blue-950/20';
    }
  };

  const getStatusBadge = (status: string) => {
    switch (status) {
      case 'ACTIVE': return <span className="px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-red-400 bg-red-900/30 rounded-full border border-red-500/20">Active</span>;
      case 'RESOLVED': return <span className="px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-green-400 bg-green-900/30 rounded-full border border-green-500/20">Resolved</span>;
      case 'DISMISSED': return <span className="px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-slate-400 bg-slate-800 rounded-full border border-slate-700">Dismissed</span>;
      default: return null;
    }
  };

  return (
    <div className="space-y-2 p-2">
      {alerts.map(alert => {
        const isSelected = selectedAlertId === alert.id;
        
        return (
          <button
            key={alert.id}
            onClick={() => onSelect(alert.id)}
            className={`w-full text-left p-3 rounded-lg border transition-all ${
              isSelected 
                ? 'bg-slate-800 border-slate-500 shadow-md ring-1 ring-slate-500' 
                : `bg-slate-900 border-slate-800 hover:border-slate-600`
            }`}
          >
            <div className="flex items-start gap-3">
              <div className={`mt-0.5 p-1.5 rounded-full border ${getSeverityColor(alert.severity)}`}>
                {getSeverityIcon(alert.severity)}
              </div>
              <div className="flex-1 min-w-0">
                <div className="flex justify-between items-start gap-2 mb-1">
                  <h3 className="font-semibold text-slate-200 text-sm truncate pr-2">
                    {alert.title}
                  </h3>
                  <div className="flex-none flex flex-col items-end gap-1">
                    {getStatusBadge(alert.status)}
                    <span className="text-[10px] text-slate-500">
                      {new Date(alert.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                    </span>
                  </div>
                </div>
                
                <div className="text-xs text-slate-400 truncate mb-2">
                  {alert.description || 'No description provided.'}
                </div>
                
                <div className="flex items-center gap-3 mt-2">
                  <span className="text-[10px] font-medium text-slate-400 bg-slate-950 px-2 py-0.5 rounded border border-slate-800">
                    {alert.alert_type.replace('_', ' ')}
                  </span>
                  {alert.segment_id && (
                    <span className="text-[10px] text-slate-500 flex items-center gap-1 truncate">
                      <MapPin className="w-3 h-3" />
                      Segment Attached
                    </span>
                  )}
                </div>
              </div>
            </div>
          </button>
        );
      })}
    </div>
  );
}
