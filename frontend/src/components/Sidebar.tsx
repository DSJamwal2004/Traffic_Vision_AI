import { Link, useLocation } from 'react-router-dom';
import { LayoutDashboard, Car, TrendingUp, Map, AlertTriangle, BarChart3, FileText, Bell, User, LogOut, X, Camera, MapPin, Route as RouteIcon } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import type { UserRole } from '../api/models';

type NavItem = {
  name: string;
  path: string;
  icon: any;
  roles?: UserRole[];
};

const navItems: NavItem[] = [
  { name: 'Dashboard', path: '/dashboard', icon: LayoutDashboard },
  { name: 'Traffic', path: '/traffic', icon: Car },
  { name: 'Predictions', path: '/predictions', icon: TrendingUp },
  { name: 'Routes', path: '/routes', icon: Map },
  { name: 'Alerts', path: '/alerts', icon: AlertTriangle, roles: ['ADMIN', 'TRAFFIC_CONTROLLER'] },
  { name: 'Analytics', path: '/analytics', icon: BarChart3 },
  { name: 'Reports', path: '/reports', icon: FileText, roles: ['ADMIN', 'TRAFFIC_CONTROLLER'] },
];

const adminNavItems: NavItem[] = [
  { name: 'Cameras', path: '/admin/cameras', icon: Camera, roles: ['ADMIN'] },
  { name: 'Segments', path: '/admin/segments', icon: MapPin, roles: ['ADMIN'] },
  { name: 'Routes', path: '/admin/routes', icon: RouteIcon, roles: ['ADMIN'] },
];

const secondaryNav: NavItem[] = [
  { name: 'Notifications', path: '/notifications', icon: Bell },
  { name: 'Profile', path: '/profile', icon: User },
];

interface SidebarProps {
  isOpen: boolean;
  onClose: () => void;
}

export function Sidebar({ isOpen, onClose }: SidebarProps) {
  const location = useLocation();
  const { role, logout, user } = useAuth();

  const filterByRole = (item: NavItem) => {
    if (!item.roles) return true;
    return role && item.roles.includes(role);
  };

  const baseClasses = "fixed inset-y-0 left-0 z-50 w-64 bg-slate-900 border-r border-slate-800 flex flex-col h-full transform transition-transform duration-300 ease-in-out lg:static lg:translate-x-0";
  const transformClasses = isOpen ? "translate-x-0" : "-translate-x-full";

  return (
    <>
      {/* Mobile overlay */}
      {isOpen && (
        <div 
          className="fixed inset-0 bg-black/50 z-40 lg:hidden"
          onClick={onClose}
        />
      )}
      
      <aside className={`${baseClasses} ${transformClasses}`}>
        <div className="p-6 flex items-center justify-between">
          <h1 className="text-xl font-bold text-white flex items-center gap-2">
            <Map className="text-blue-500" />
            Traffic Vision AI
          </h1>
          <button onClick={onClose} aria-label="Close sidebar" className="lg:hidden text-slate-400 hover:text-white">
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 px-4 space-y-1 overflow-y-auto">
          {navItems.filter(filterByRole).map((item) => {
            const isActive = location.pathname.startsWith(item.path);
            return (
              <Link
                key={item.name}
                to={item.path}
                onClick={() => onClose()}
                className={`flex items-center gap-3 px-3 py-2.5 rounded-md text-sm font-medium transition-colors ${
                  isActive 
                    ? 'bg-blue-600/10 text-blue-400' 
                    : 'text-slate-400 hover:bg-slate-800/50 hover:text-slate-200'
                }`}
              >
                <item.icon className="w-5 h-5" />
                {item.name}
              </Link>
            );
          })}
          
          {role === 'ADMIN' && (
            <div className="pt-4 mt-2 border-t border-slate-800">
              <h3 className="px-3 mb-2 text-xs font-semibold text-slate-500 uppercase tracking-wider">
                Administration
              </h3>
              <div className="space-y-1">
                {adminNavItems.map((item) => {
                  const isActive = location.pathname.startsWith(item.path);
                  return (
                    <Link
                      key={item.name}
                      to={item.path}
                      onClick={() => onClose()}
                      className={`flex items-center gap-3 px-3 py-2 rounded-md text-sm font-medium transition-colors ${
                        isActive 
                          ? 'bg-blue-600/10 text-blue-400' 
                          : 'text-slate-400 hover:bg-slate-800/50 hover:text-slate-200'
                      }`}
                    >
                      <item.icon className="w-5 h-5" />
                      {item.name}
                    </Link>
                  );
                })}
              </div>
            </div>
          )}
        </nav>

        <div className="p-4 border-t border-slate-800 bg-slate-900/50">
          <div className="px-3 py-2 mb-2">
            <p className="text-sm font-medium text-white truncate">{user?.full_name}</p>
            <p className="text-xs text-slate-500 truncate">{user?.role}</p>
          </div>
          <nav className="space-y-1">
            {secondaryNav.filter(filterByRole).map((item) => {
              const isActive = location.pathname === item.path;
              return (
                <Link
                  key={item.name}
                  to={item.path}
                  onClick={() => onClose()}
                  className={`flex items-center gap-3 px-3 py-2 rounded-md text-sm font-medium transition-colors ${
                    isActive 
                      ? 'bg-slate-800 text-white' 
                      : 'text-slate-400 hover:bg-slate-800/50 hover:text-slate-200'
                  }`}
                >
                  <item.icon className="w-5 h-5" />
                  {item.name}
                </Link>
              );
            })}
            <button
              onClick={() => logout()}
              className="w-full flex items-center gap-3 px-3 py-2 rounded-md text-sm font-medium text-red-400/80 hover:bg-red-500/10 hover:text-red-400 transition-colors mt-2"
            >
              <LogOut className="w-5 h-5" />
              Sign Out
            </button>
          </nav>
        </div>
      </aside>
    </>
  );
}
