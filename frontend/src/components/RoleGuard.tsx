import type { ReactNode } from 'react';
import { useAuth } from '../contexts/AuthContext';
import type { UserRole } from '../api/models';
import { AlertTriangle } from 'lucide-react';

interface RoleGuardProps {
  allowedRoles: UserRole[];
  children: ReactNode;
  fallback?: ReactNode;
}

export function RoleGuard({ allowedRoles, children, fallback }: RoleGuardProps) {
  const { role, isLoading } = useAuth();

  if (isLoading) return null;

  if (!role || !allowedRoles.includes(role)) {
    if (fallback !== undefined) return <>{fallback}</>;
    
    return (
      <div className="flex h-full flex-col items-center justify-center p-8 text-center bg-slate-900 border border-slate-800 rounded-lg">
        <AlertTriangle className="h-12 w-12 text-yellow-500 mb-4" />
        <h2 className="text-xl font-bold text-white mb-2">Access Denied</h2>
        <p className="text-slate-400">You do not have permission to view this content.</p>
      </div>
    );
  }

  return <>{children}</>;
}
