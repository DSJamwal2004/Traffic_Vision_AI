import { useState, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useAlertsPage, ALERTS_PAGE_SIZE, type AlertStatusFilter } from '../../api/queries';
import { useAuth } from '../../contexts/AuthContext';
import { AlertList } from './AlertList';
import { AlertDetail } from './AlertDetail';
import { ReportIncidentModal } from './ReportIncidentModal';
import { AlertTriangle, Plus, Filter, ChevronLeft, ChevronRight } from 'lucide-react';
import { SPLIT_LAYOUT_QUERY, useMediaQuery } from '../../hooks/useMediaQuery';
import { Button, EmptyState } from '../../components/ui/primitives';

export function AlertsWorkspace() {
  const [searchParams, setSearchParams] = useSearchParams();
  const urlAlertId = searchParams.get('alert_id');
  const [selectedAlertId, setSelectedAlertId] = useState<string | null>(urlAlertId);
  const [isIncidentModalOpen, setIsIncidentModalOpen] = useState(false);
  
  // Filters
  const [statusFilter, setStatusFilter] = useState<AlertStatusFilter | ''>('');
  const [severityFilter, setSeverityFilter] = useState('');
  const [typeFilter, setTypeFilter] = useState('');
  const [page, setPage] = useState(0);

  const { user } = useAuth();
  // Filtering and pagination happen on the server, so alerts beyond the first
  // page are reachable and counts are exact (AUDIT-018).
  const { data, isLoading, isError, isPlaceholderData } = useAlertsPage(
    { status: statusFilter, severity: severityFilter, alertType: typeFilter },
    page,
  );
  const filteredAlerts = data?.items;
  const total = data?.total ?? 0;
  const pageCount = Math.max(1, Math.ceil(total / ALERTS_PAGE_SIZE));

  // Side by side (tablet and up), open the newest alert instead of an empty detail pane.
  // Not stored as a selection: the URL and list behave exactly as before.
  const isSplitLayout = useMediaQuery(SPLIT_LAYOUT_QUERY);
  const shownAlertId =
    selectedAlertId ?? (isSplitLayout && !isPlaceholderData ? filteredAlerts?.[0]?.id ?? null : null);

  // Any filter change starts again from the first page, in the same render
  // (an effect would first request the new filter at the old offset).
  const changeFilter = (apply: () => void) => {
    apply();
    setPage(0);
  };

  // If the total shrinks (alerts resolved/deleted), stay on a page that exists.
  useEffect(() => {
    if (data && page > 0 && page >= pageCount) setPage(pageCount - 1);
  }, [data, page, pageCount]);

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

  return (
    <div className="flex flex-col h-full">
      
      {/* Header & Filters */}
      <div className="flex-none px-4 md:px-6 py-3 border-b border-slate-800 flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div>
          <h2 className="sr-only">
            <AlertTriangle className="w-6 h-6 text-orange-500" />
            Alerts & Incidents
          </h2>
          <p className="text-sm text-slate-400">Live incidents and congestion alerts on the corridor, newest first.</p>
        </div>
        
        <div className="flex flex-wrap items-center gap-3 w-full md:w-auto">
          <div className="flex w-full sm:w-auto min-w-0 items-center gap-1 sm:gap-2 bg-slate-950 p-1 rounded-lg border border-slate-800">
            <Filter className="w-4 h-4 shrink-0 text-slate-500 ml-2" aria-hidden="true" />
            
            <select aria-label="Filter by status" 
              value={statusFilter}
              onChange={(e) => changeFilter(() => setStatusFilter(e.target.value as AlertStatusFilter | ''))}
              className="min-w-0 flex-1 sm:flex-none bg-transparent text-sm text-slate-300 border-none focus:ring-0 cursor-pointer outline-none"
            >
              <option value="">Any status</option>
              <option value="ACTIVE">Active</option>
              <option value="RESOLVED">Resolved</option>
              <option value="DISMISSED">Dismissed</option>
            </select>
            <div className="w-px h-4 shrink-0 bg-slate-800" aria-hidden="true" />
            
            <select aria-label="Filter by severity" 
              value={severityFilter}
              onChange={(e) => changeFilter(() => setSeverityFilter(e.target.value))}
              className="min-w-0 flex-1 sm:flex-none bg-transparent text-sm text-slate-300 border-none focus:ring-0 cursor-pointer outline-none"
            >
              <option value="">Any severity</option>
              <option value="CRITICAL">Critical</option>
              <option value="HIGH">High</option>
              <option value="MEDIUM">Medium</option>
              <option value="LOW">Low</option>
            </select>
            <div className="w-px h-4 shrink-0 bg-slate-800" aria-hidden="true" />
            
            <select aria-label="Filter by type" 
              value={typeFilter}
              onChange={(e) => changeFilter(() => setTypeFilter(e.target.value))}
              className="min-w-0 flex-1 sm:flex-none bg-transparent text-sm text-slate-300 border-none focus:ring-0 cursor-pointer outline-none"
            >
              <option value="">Any type</option>
              <option value="CONGESTION">Congestion</option>
              <option value="ACCIDENT">Accident</option>
              <option value="ROAD_CLOSURE">Road Closure</option>
              <option value="WEATHER">Weather</option>
              <option value="ROADWORKS">Roadworks</option>
              <option value="EMERGENCY">Emergency</option>
            </select>
          </div>
          
          {isControllerOrAdmin && (
            <Button variant="primary" icon={Plus} onClick={() => setIsIncidentModalOpen(true)}>
              Report incident
            </Button>
          )}
        </div>
      </div>

      {/* Workspace Area */}
      <div className="flex-1 flex flex-col md:flex-row overflow-hidden">
        
        {/* List Panel */}
        <div className="w-full md:w-96 flex-none border-r border-slate-800 overflow-y-auto">
          {isError ? (
            <div className="p-4 text-center text-sm text-red-400">Failed to load alerts.</div>
          ) : (
            <div className={isPlaceholderData ? 'opacity-50 pointer-events-none transition-opacity' : undefined} aria-busy={isPlaceholderData}>
              <AlertList 
                alerts={filteredAlerts} 
                isLoading={isLoading} 
                selectedAlertId={shownAlertId}
                onSelect={handleSelectAlert}
              />
              {data && total > 0 && !isPlaceholderData && (
                <div className="flex items-center justify-between px-4 py-3 border-t border-slate-800 text-xs text-slate-400">
                  <span>
                    {page * ALERTS_PAGE_SIZE + 1}–{Math.min((page + 1) * ALERTS_PAGE_SIZE, total)} of {total}
                  </span>
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      onClick={() => setPage(p => Math.max(0, p - 1))}
                      disabled={page === 0}
                      aria-label="Previous page"
                      className="p-1 rounded hover:bg-slate-800 disabled:opacity-30 disabled:cursor-not-allowed"
                    >
                      <ChevronLeft className="w-4 h-4" />
                    </button>
                    <span>Page {page + 1} / {pageCount}</span>
                    <button
                      type="button"
                      onClick={() => setPage(p => Math.min(pageCount - 1, p + 1))}
                      disabled={page + 1 >= pageCount}
                      aria-label="Next page"
                      className="p-1 rounded hover:bg-slate-800 disabled:opacity-30 disabled:cursor-not-allowed"
                    >
                      <ChevronRight className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
        
        {/* Detail Panel */}
        <div className={`flex-1 overflow-hidden p-3 md:p-4 ${shownAlertId ? "" : "hidden md:block"}`}>
          {shownAlertId ? (
            <AlertDetail alertId={shownAlertId} />
          ) : (
            <div className="h-full grid place-items-center rounded-md border border-dashed border-slate-800">
              <EmptyState icon={AlertTriangle} title="Pick an alert" hint="Its details, location and actions open here." />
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
