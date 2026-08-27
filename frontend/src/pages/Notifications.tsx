import { useNotifications, useMarkNotificationRead } from '../api/queries';
import { Spinner } from '../components/ui/Spinner';
import { ErrorState } from '../components/ui/ErrorState';
import { Bell, Navigation } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

export function Notifications() {
  const { data: notifications, isLoading, isError, refetch } = useNotifications();
  const { mutate: markRead } = useMarkNotificationRead();
  const navigate = useNavigate();

  const handleNotificationClick = (id: string, alertId: string | null) => {
    markRead(id);
    if (alertId) {
      navigate(`/alerts?alert_id=${alertId}`);
    }
  };

  if (isLoading) {
    return (
      <div className="flex h-full items-center justify-center">
        <Spinner size={32} />
      </div>
    );
  }

  if (isError) {
    return (
      <div className="flex h-full items-center justify-center p-4">
        <ErrorState message="Failed to load notifications" onRetry={refetch} />
      </div>
    );
  }

  const unreadCount = notifications?.filter(n => !n.read_at).length || 0;

  return (
    <div className="h-full flex flex-col bg-slate-950 p-6 md:p-8 max-w-4xl mx-auto w-full">
      <div className="flex justify-between items-center mb-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-100 flex items-center gap-3">
            <Bell className="w-6 h-6 text-blue-400" />
            Notifications
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            You have {unreadCount} unread notification{unreadCount !== 1 ? 's' : ''}.
          </p>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto pr-2 space-y-3">
        {notifications?.length === 0 && (
          <div className="text-center p-8 bg-slate-900 border border-slate-800 rounded-lg text-slate-400">
            No notifications available.
          </div>
        )}

        {notifications?.map((n) => {
          const isRead = !!n.read_at;
          return (
            <button
              key={n.id}
              onClick={() => handleNotificationClick(n.id, n.alert_id)}
              className={`w-full text-left p-4 rounded-lg border transition-all ${
                isRead 
                  ? 'bg-slate-900/50 border-slate-800' 
                  : 'bg-slate-900 border-blue-500/30 shadow-[0_0_15px_rgba(59,130,246,0.1)]'
              } hover:border-slate-600 focus:outline-none focus:ring-2 focus:ring-blue-500`}
            >
              <div className="flex items-start gap-4">
                <div className={`mt-1 flex-none w-2 h-2 rounded-full ${isRead ? 'bg-transparent' : 'bg-blue-500'}`} />
                <div className="flex-1">
                  <div className="flex justify-between items-start gap-2">
                    <h3 className={`text-sm font-semibold ${isRead ? 'text-slate-300' : 'text-slate-100'}`}>
                      {n.title}
                    </h3>
                    <span className="text-xs text-slate-500 flex-none whitespace-nowrap">
                      {new Date(n.created_at).toLocaleString()}
                    </span>
                  </div>
                  <p className="text-sm text-slate-400 mt-1 leading-relaxed">
                    {n.message}
                  </p>
                  
                  {n.alert_id && (
                    <div className="mt-3 flex items-center gap-1.5 text-xs font-medium text-blue-400 hover:text-blue-300 transition-colors">
                      <Navigation className="w-3 h-3" />
                      View Related Alert
                    </div>
                  )}
                </div>
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}
