import { Outlet, NavLink } from 'react-router-dom';
import { Camera, MapPin, Route as RouteIcon } from 'lucide-react';

export function AdminWorkspace() {
  return (
    <div className="flex flex-col h-full bg-slate-950">
      <div className="px-6 py-4 border-b border-slate-800 bg-slate-900/50">
        <h1 className="text-2xl font-bold text-white mb-4">Administration</h1>
        <div className="flex items-center gap-4 border-b border-slate-800">
          <NavLink
            to="/admin/cameras"
            className={({ isActive }) =>
              `flex items-center gap-2 px-4 py-2 border-b-2 font-medium text-sm transition-colors ${
                isActive
                  ? 'border-blue-500 text-blue-400'
                  : 'border-transparent text-slate-400 hover:text-slate-200 hover:border-slate-700'
              }`
            }
          >
            <Camera className="w-4 h-4" />
            Cameras
          </NavLink>
          
          <NavLink
            to="/admin/segments"
            className={({ isActive }) =>
              `flex items-center gap-2 px-4 py-2 border-b-2 font-medium text-sm transition-colors ${
                isActive
                  ? 'border-blue-500 text-blue-400'
                  : 'border-transparent text-slate-400 hover:text-slate-200 hover:border-slate-700'
              }`
            }
          >
            <MapPin className="w-4 h-4" />
            Segments
          </NavLink>
          
          <NavLink
            to="/admin/routes"
            className={({ isActive }) =>
              `flex items-center gap-2 px-4 py-2 border-b-2 font-medium text-sm transition-colors ${
                isActive
                  ? 'border-blue-500 text-blue-400'
                  : 'border-transparent text-slate-400 hover:text-slate-200 hover:border-slate-700'
              }`
            }
          >
            <RouteIcon className="w-4 h-4" />
            Routes
          </NavLink>
        </div>
      </div>
      
      <div className="flex-1 overflow-hidden relative">
        <Outlet />
      </div>
    </div>
  );
}
