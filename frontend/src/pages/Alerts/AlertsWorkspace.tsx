import { useState, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useAlerts } from '../../api/queries';
import { useAuth } from '../../contexts/AuthContext';
import { AlertList } from './AlertList';
import { AlertDetail } from './AlertDetail';
import { ReportIncidentModal } from './ReportIncidentModal';
import { AlertTriangle, Plus, Filter } from 'lucide-react';

export function AlertsWorkspace() {
  const [searchParams, setSearchParams] = useSearchParams();
  const urlAlertId = searchParams.get('alert_id');
  const [selectedAlertId, setSelectedAlertId] = useState<string | null>(urlAlertId);
  const [isIncidentModalOpen, setIsIncidentModalOpen] = useState(false);
  
  // Filters
  const [statusFilter, setStatusFilter] = useState('');
  const [severityFilter, setSeverityFilter] = useState('');
  const [typeFilter, setTypeFilter] = useState('');
  
  const { user } = useAuth();
  const { data: alerts, isLoading, isError } = useAlerts();

  // Sync state from URL
  useEffect(() => {
    if (urlAlertId) {
      setSelectedAlertId(urlAlertId);
    } else {
      setSelectedAlertId(null);
    }
  }, [urlAlertId]);

  const handleSelectAlert = (id: string) => {
    setSelectedAlertId(id);
    setSearchParams({ alert_id: id });
  };

  const isControllerOrAdmin = user?.role === 'ADMIN' || user?.role === 'TRAFFIC_CONTROLLER';

  // Apply filters locally (since API might not support all combinations easily or we have them all)
  const filteredAlerts = alerts?.filter(a => {
    if (statusFilter && a.status !== statusFilter) return false;
    if (severityFilter && a.severity !== severityFilter) return false;
    if (typeFilter && a.alert_type !== typeFilter) return false;
    return true;
  });

  return (
    <div className="flex flex-col h-full bg-slate-950">
      
      {/* Header & Filters */}
      <div className="flex-none p-4 border-b border-slate-800 bg-slate-900 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-100 flex items-center gap-2">
            <AlertTriangle className="w-6 h-6 text-orange-500" />
            Alerts & Incidents
          </h1>
          <p className="text-xs text-slate-400 mt-1">Operational view of traffic conditions</p>
        </div>
        
        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-2 bg-slate-950 p-1 rounded-lg border border-slate-800">
            <Filter className="w-4 h-4 text-slate-500 ml-2" />
            
            <select 
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="bg-transparent text-sm text-slate-300 border-none focus:ring-0 cursor-pointer outline-none"
            >
              <option value="">All Status</option>
              <option value="ACTIVE">Active</option>
              <option value="RESOLVED">Resolved</option>
              <option value="DISMISSED">Dismissed</option>
            </select>
            <div className="w-px h-4 bg-slate-800" />
            
            <select 
              value={severityFilter}
              onChange={(e) => setSeverityFilter(e.target.value)}
              className="bg-transparent text-sm text-slate-300 border-none focus:ring-0 cursor-pointer outline-none"
            >
              <option value="">All Severities</option>
              <option value="CRITICAL">Critical</option>
              <option value="HIGH">High</option>
              <option value="MEDIUM">Medium</option>
              <option value="LOW">Low</option>
            </select>
            <div className="w-px h-4 bg-slate-800" />
            
            <select 
              value={typeFilter}
              onChange={(e) => setTypeFilter(e.target.value)}
              className="bg-transparent text-sm text-slate-300 border-none focus:ring-0 cursor-pointer outline-none"
            >
              <option value="">All Types</option>
              <option value="CONGESTION">Congestion</option>
              <option value="ACCIDENT">Accident</option>
              <option value="ROAD_CLOSURE">Road Closure</option>
              <option value="WEATHER">Weather</option>
              <option value="ROADWORKS">Roadworks</option>
              <option value="EMERGENCY">Emergency</option>
              <option value="OTHER">Other</option>
            </select>
          </div>
          
          {isControllerOrAdmin && (
            <button
              onClick={() => setIsIncidentModalOpen(true)}
              className="flex items-center gap-1.5 px-3 py-2 bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium rounded-lg transition-colors"
            >
              <Plus className="w-4 h-4" />
              Report Incident
            </button>
          )}
        </div>
      </div>

      {/* Workspace Area */}
      <div className="flex-1 flex flex-col md:flex-row overflow-hidden">
        
        {/* List Panel */}
        <div className="w-full md:w-96 flex-none border-r border-slate-800 bg-slate-950 overflow-y-auto">
          {isError ? (
            <div className="p-4 text-center text-sm text-red-400">Failed to load alerts.</div>
          ) : (
            <AlertList 
              alerts={filteredAlerts} 
              isLoading={isLoading} 
              selectedAlertId={selectedAlertId}
              onSelect={handleSelectAlert}
            />
          )}
        </div>
        
        {/* Detail Panel */}
        <div className="flex-1 overflow-hidden p-4 md:p-6 bg-slate-950">
          {selectedAlertId ? (
            <AlertDetail alertId={selectedAlertId} />
          ) : (
            <div className="h-full flex items-center justify-center border border-dashed border-slate-800 rounded-xl bg-slate-900/50">
              <div className="text-center text-slate-500">
                <AlertTriangle className="w-12 h-12 mx-auto mb-3 opacity-20" />
                <p>Select an alert from the list to view details</p>
              </div>
            </div>
          )}
        </div>
      </div>

      <ReportIncidentModal 
        isOpen={isIncidentModalOpen} 
        onClose={() => setIsIncidentModalOpen(false)} 
      />
    </div>
  );
}
