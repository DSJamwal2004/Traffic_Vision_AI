import { Link, useLocation } from 'react-router-dom';
import { LayoutDashboard, Car, TrendingUp, Map, AlertTriangle, BarChart3, FileText, Bell, User, LogOut, X, Camera, MapPin, Route as RouteIcon } from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import type { UserRole } from '../api/models';
import { BrandMark } from './ui/BrandMark';

type NavItem = {
  name: string;
  path: string;
  icon: LucideIcon;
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

const ROLE_LABELS: Record<string, string> = {
  ADMIN: 'Administrator',
  TRAFFIC_CONTROLLER: 'Traffic controller',
  PUBLIC_USER: 'Public user',
};

interface SidebarProps {
  isOpen: boolean;
  onClose: () => void;
}

function NavRow({ item, isActive, onNavigate }: { item: NavItem; isActive: boolean; onNavigate: () => void }) {
  return (
    <Link
      to={item.path}
      onClick={onNavigate}
      aria-current={isActive ? 'page' : undefined}
      className={`relative flex items-center gap-3 pl-4 pr-3 py-2 rounded-md text-[15px] font-medium transition-colors duration-150 ${
        isActive
          ? 'bg-blue-600/12 text-slate-50'
          : 'text-slate-400 hover:bg-slate-800/60 hover:text-slate-100'
      }`}
    >
      {isActive && <span aria-hidden="true" className="lane-marker absolute left-0 top-1.5 bottom-1.5 w-[3px] rounded-full" />}
      <item.icon className={`w-[18px] h-[18px] ${isActive ? 'text-blue-400' : ''}`} />
      {item.name}
    </Link>
  );
}

export function Sidebar({ isOpen, onClose }: SidebarProps) {
  const location = useLocation();
  const { role, logout, user } = useAuth();

  const filterByRole = (item: NavItem) => {
    if (!item.roles) return true;
    return role && item.roles.includes(role);
  };

  const baseClasses = "fixed inset-y-0 left-0 z-50 w-64 bg-slate-950 border-r border-slate-800 flex flex-col h-full transform transition-transform duration-300 ease-in-out lg:static lg:translate-x-0";
  const transformClasses = isOpen ? "translate-x-0" : "-translate-x-full";

  return (
    <>
      {/* Mobile overlay */}
      {isOpen && (
        <div
          className="fixed inset-0 bg-black/60 z-40 lg:hidden"
          onClick={onClose}
        />
      )}

      <aside className={`${baseClasses} ${transformClasses}`}>
        <div className="px-5 h-16 flex items-center justify-between border-b border-slate-800">
          <Link to="/dashboard" onClick={onClose} className="flex items-center gap-2.5">
            <BrandMark className="w-8 h-8" />
            <span className="leading-tight">
              <span className="block font-display text-lg font-bold text-slate-50 tracking-wide">Traffic Vision AI</span>
              <span className="block text-xs text-slate-500">Pune west corridor</span>
            </span>
          </Link>
          <button onClick={onClose} aria-label="Close sidebar" className="lg:hidden text-slate-400 hover:text-white">
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav aria-label="Main" className="flex-1 px-3 py-4 space-y-0.5 overflow-y-auto">
          {navItems.filter(filterByRole).map((item) => (
            <NavRow key={item.path} item={item} isActive={location.pathname.startsWith(item.path)} onNavigate={onClose} />
          ))}

          {role === 'ADMIN' && (
            <div className="pt-4 mt-4 border-t border-dashed border-slate-800">
              <h3 className="px-4 mb-1.5 text-sm font-semibold text-slate-500">
                Administration
              </h3>
              <div className="space-y-0.5">
                {adminNavItems.map((item) => (
                  <NavRow key={item.path} item={item} isActive={location.pathname.startsWith(item.path)} onNavigate={onClose} />
                ))}
              </div>
            </div>
          )}
        </nav>

        <div className="p-3 border-t border-slate-800">
          <div className="px-4 py-2 mb-1">
            <p className="text-sm font-semibold text-slate-100 truncate">{user?.full_name}</p>
            <p className="text-xs text-slate-500 truncate">{(user?.role && ROLE_LABELS[user.role]) || user?.role}</p>
          </div>
          <nav aria-label="Account" className="space-y-0.5">
            {secondaryNav.filter(filterByRole).map((item) => (
              <NavRow key={item.path} item={item} isActive={location.pathname === item.path} onNavigate={onClose} />
            ))}
            <button
              onClick={() => logout()}
              className="w-full flex items-center gap-3 pl-4 pr-3 py-2 rounded-md text-[15px] font-medium text-slate-400 hover:bg-red-500/10 hover:text-red-400 transition-colors duration-150"
            >
              <LogOut className="w-[18px] h-[18px]" />
              Sign out
            </button>
          </nav>
        </div>
      </aside>
    </>
  );
}
