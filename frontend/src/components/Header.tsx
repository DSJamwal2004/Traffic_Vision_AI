import { Bell, Menu, User } from 'lucide-react';
import { useLocation, useNavigate, Link } from 'react-router-dom';
import { useState, useRef, useEffect } from 'react';
import { useNotifications, useMarkNotificationRead, useCongestionHeatmap } from '../api/queries';
import { useAuth } from '../contexts/AuthContext';
import { TrafficFeedStatus } from './ui/TrafficFeedStatus';

interface HeaderProps {
  onMenuClick: () => void;
}

export function Header({ onMenuClick }: HeaderProps) {
  const location = useLocation();
  const navigate = useNavigate();
  const { user } = useAuth();
  
  const [isNotifOpen, setIsNotifOpen] = useState(false);
  const notifRef = useRef<HTMLDivElement>(null);
  
  // Only fetch notifications if authenticated
  const { data: notifications } = useNotifications();
  const { data: heatmapData } = useCongestionHeatmap();
  const { mutate: markRead } = useMarkNotificationRead();
  
  let maxRecordedAt = null;
  if (heatmapData && heatmapData.length > 0) {
    maxRecordedAt = heatmapData.reduce((latest, current) => {
      if (!latest || current.recorded_at > latest) return current.recorded_at;
      return latest;
    }, null as string | null);
  }
  
  const unreadCount = notifications?.filter(n => !n.read_at).length || 0;
  const recentNotifications = notifications?.slice(0, 5) || [];

  // Close dropdown on click outside
  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (notifRef.current && !notifRef.current.contains(event.target as Node)) {
        setIsNotifOpen(false);
      }
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const handleNotificationClick = (id: string, alertId: string | null) => {
    markRead(id);
    setIsNotifOpen(false);
    if (alertId) {
      navigate(`/alerts?alert_id=${alertId}`);
    }
  };

  const getPageTitle = () => {
    const path = location.pathname;
    if (path === '/' || path === '/dashboard') return 'Dashboard';
    if (path.startsWith('/traffic')) return 'Traffic Explorer';
    if (path.startsWith('/predictions')) return 'Prediction Center';
    if (path.startsWith('/routes')) return 'Route Intelligence';
    if (path.startsWith('/alerts')) return 'Alerts & Incidents';
    if (path.startsWith('/notifications')) return 'Notifications';
    if (path.startsWith('/analytics')) return 'System Analytics';
    if (path.startsWith('/reports')) return 'Reporting Center';
    if (path === '/admin/cameras') return 'Administration — Cameras';
    if (path === '/admin/segments') return 'Administration — Segments';
    if (path === '/admin/routes') return 'Administration — Routes';
    if (path.startsWith('/admin')) return 'Administration';
    if (path === '/profile') return 'User Profile';
    return 'Traffic Vision AI';
  };

  return (
    <header className="h-16 border-b border-slate-800 bg-slate-900/50 backdrop-blur-sm flex items-center justify-between px-4 lg:px-8 z-20 sticky top-0">
      <div className="flex items-center gap-4">
        <button 
          onClick={onMenuClick}
          aria-label="Open navigation menu"
          className="lg:hidden p-2 -ml-2 text-slate-400 hover:text-white rounded-md hover:bg-slate-800 transition-colors"
        >
          <Menu className="w-5 h-5" />
        </button>
        <h1 className="text-lg font-semibold text-white">
          {getPageTitle()}
        </h1>
      </div>

      <div className="flex items-center gap-2 lg:gap-4">
        <TrafficFeedStatus lastUpdated={maxRecordedAt} />
        
        <div className="h-6 w-px bg-slate-800 hidden lg:block mx-1"></div>

        {/* Notification Bell & Dropdown */}
        <div className="relative" ref={notifRef}>
          <button 
            onClick={() => setIsNotifOpen(!isNotifOpen)}
            aria-label="Notifications"
            className="p-2 text-slate-400 hover:text-white rounded-full hover:bg-slate-800 transition-colors relative"
          >
            <Bell className="w-5 h-5" />
            {unreadCount > 0 && (
              <span className="absolute top-1 right-1 w-2.5 h-2.5 bg-blue-500 rounded-full border-2 border-slate-900"></span>
            )}
          </button>
          
          {isNotifOpen && (
            <div className="absolute right-0 mt-2 w-80 bg-slate-900 border border-slate-700 rounded-lg shadow-2xl overflow-hidden z-50">
              <div className="p-3 border-b border-slate-800 flex justify-between items-center bg-slate-950">
                <h3 className="font-semibold text-slate-200">Notifications</h3>
                {unreadCount > 0 && (
                  <span className="text-xs font-medium text-blue-400 bg-blue-900/20 px-2 py-0.5 rounded-full">
                    {unreadCount} unread
                  </span>
                )}
              </div>
              
              <div className="max-h-80 overflow-y-auto flex flex-col">
                {recentNotifications.length === 0 ? (
                  <div className="p-4 text-center text-sm text-slate-500">
                    No new notifications
                  </div>
                ) : (
                  recentNotifications.map(n => {
                    const isRead = !!n.read_at;
                    return (
                      <button 
                        key={n.id}
                        onClick={() => handleNotificationClick(n.id, n.alert_id)}
                        className={`text-left p-3 border-b border-slate-800/50 hover:bg-slate-800/50 transition-colors ${!isRead ? 'bg-slate-800/20' : ''}`}
                      >
                        <div className="flex items-start gap-3">
                          <div className={`mt-1.5 w-1.5 h-1.5 rounded-full flex-none ${!isRead ? 'bg-blue-500' : 'bg-transparent'}`} />
                          <div>
                            <div className={`text-sm font-medium ${isRead ? 'text-slate-300' : 'text-slate-100'}`}>
                              {n.title}
                            </div>
                            <div className="text-xs text-slate-400 mt-0.5 line-clamp-2">
                              {n.message}
                            </div>
                            <div className="text-[10px] text-slate-500 mt-1">
                              {new Date(n.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                            </div>
                          </div>
                        </div>
                      </button>
                    );
                  })
                )}
              </div>
              
              <div className="p-2 border-t border-slate-800 bg-slate-950">
                <Link 
                  to="/notifications" 
                  onClick={() => setIsNotifOpen(false)}
                  className="block w-full text-center py-1.5 text-xs font-medium text-blue-400 hover:text-blue-300 hover:bg-blue-900/20 rounded transition-colors"
                >
                  View all notifications
                </Link>
              </div>
            </div>
          )}
        </div>
        
        <div className="h-6 w-px bg-slate-800 hidden lg:block"></div>
        
        <button 
          aria-label="User profile"
          className="flex items-center gap-2 p-1.5 pr-3 text-sm font-medium text-slate-300 hover:text-white rounded-full hover:bg-slate-800 transition-colors"
        >
          <div className="w-7 h-7 bg-slate-700 rounded-full flex items-center justify-center">
            <User className="w-4 h-4" />
          </div>
          <span className="hidden lg:block truncate max-w-[100px]">{user?.full_name || 'Profile'}</span>
        </button>
      </div>
    </header>
  );
}
