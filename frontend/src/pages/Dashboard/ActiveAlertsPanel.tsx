import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Badge } from '../../components/ui/Badge';
import { Skeleton } from '../../components/ui/Skeleton';
import { ErrorState } from '../../components/ui/ErrorState';
import { useAlerts } from '../../api/queries';
import { AlertTriangle, AlertCircle, Info, Navigation } from 'lucide-react';
import { Link } from 'react-router-dom';
import { useAuth } from '../../contexts/AuthContext';

export function ActiveAlertsPanel() {
  // Server-side ACTIVE filter: the panel must not depend on the first page of all alerts (AUDIT-018).
  const { data, isLoading, isError, refetch } = useAlerts(null, { status: 'ACTIVE', limit: 5 });
  const { role } = useAuth();
  const canManageAlerts = role === 'ADMIN' || role === 'TRAFFIC_CONTROLLER';

  if (isLoading) {
    return (
      <Card className="h-full">
        <CardHeader>
          <CardTitle>Active Alerts</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {[1, 2, 3].map(i => <Skeleton key={i} className="h-16 w-full" />)}
        </CardContent>
      </Card>
    );
  }

  if (isError) {
    return (
      <Card className="h-full border-red-500/20">
        <ErrorState message="Failed to load alerts" onRetry={refetch} />
      </Card>
    );
  }

  const activeAlerts = (data || []).filter(a => a.status === 'ACTIVE').slice(0, 5); // Take top 5

  const getSeverityIcon = (severity: string) => {
    switch (severity) {
      case 'CRITICAL': return <AlertTriangle className="w-4 h-4 text-red-500" />;
      case 'HIGH': return <AlertTriangle className="w-4 h-4 text-orange-500" />;
      case 'MEDIUM': return <AlertCircle className="w-4 h-4 text-yellow-500" />;
      case 'LOW': return <Info className="w-4 h-4 text-blue-500" />;
      default: return <Info className="w-4 h-4 text-slate-400" />;
    }
  };

  const getSeverityBadge = (severity: string) => {
    switch (severity) {
      case 'CRITICAL': return <Badge variant="error">CRITICAL</Badge>;
      case 'HIGH': return <Badge variant="warning">HIGH</Badge>;
      case 'MEDIUM': return <Badge variant="warning">MED</Badge>;
      case 'LOW': return <Badge variant="info">LOW</Badge>;
      default: return <Badge>{severity}</Badge>;
    }
  };

  return (
    <Card className="h-full flex flex-col">
      <CardHeader>
        <div className="flex items-center justify-between w-full">
          <CardTitle className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-yellow-500" />
            Active Alerts
          </CardTitle>
          {canManageAlerts && (
            <Link to="/alerts" className="text-xs text-blue-400 hover:text-blue-300 flex items-center gap-1">
              Manage <Navigation className="w-3 h-3" />
            </Link>
          )}
        </div>
      </CardHeader>
      <CardContent className="flex-1 overflow-y-auto">
        {activeAlerts.length === 0 ? (
          <div className="text-center text-slate-500 py-6">
            No active alerts at this time
          </div>
        ) : (
          <div className="space-y-3">
            {activeAlerts.map(alert => {
              const isResolved = alert.status === 'RESOLVED';
              return (
                <Link 
                  to={`/alerts?alert_id=${alert.id}`}
                  key={alert.id} 
                  className={`p-3 rounded-lg border transition-colors flex items-start gap-3 ${
                    isResolved ? 'bg-green-950/20 border-green-900/30' :
                    'bg-slate-800/30 border-slate-700/50 hover:bg-slate-800/50'
                  }`}
                >
                  <div className="mt-0.5 bg-slate-900 p-1.5 rounded">
                    {getSeverityIcon(alert.severity)}
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between mb-1">
                      <h4 className="text-sm font-medium text-slate-200 truncate pr-2" title={alert.title}>
                        {alert.title}
                      </h4>
                      {getSeverityBadge(alert.severity)}
                    </div>
                    <div className="flex items-center gap-3 text-xs text-slate-400">
                      <span className="truncate max-w-[100px]">{alert.alert_type.replace('_', ' ')}</span>
                      <span className="text-slate-600">•</span>
                      <span>{new Date(alert.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
                    </div>
                  </div>
                </Link>
              );
            })}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
