import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AppLayout } from './layouts/AppLayout';
import { Suspense, lazy } from 'react';
import { Spinner } from './components/ui/Spinner';

const Dashboard = lazy(() => import('./pages/Dashboard').then(m => ({ default: m.Dashboard })));
const TrafficExplorer = lazy(() => import('./pages/TrafficExplorer').then(m => ({ default: m.TrafficExplorer })));
const PredictionCenter = lazy(() => import('./pages/PredictionCenter').then(m => ({ default: m.PredictionCenter })));
const RouteIntelligence = lazy(() => import('./pages/RouteIntelligence/RouteIntelligence').then(m => ({ default: m.RouteIntelligence })));
const AlertsWorkspace = lazy(() => import('./pages/Alerts/AlertsWorkspace').then(m => ({ default: m.AlertsWorkspace })));
const Notifications = lazy(() => import('./pages/Notifications').then(m => ({ default: m.Notifications })));
const AnalyticsWorkspace = lazy(() => import('./pages/Analytics/AnalyticsWorkspace').then(m => ({ default: m.AnalyticsWorkspace })));
const ReportsWorkspace = lazy(() => import('./pages/Reports/ReportsWorkspace').then(m => ({ default: m.ReportsWorkspace })));
const AdminWorkspace = lazy(() => import('./pages/Admin/AdminWorkspace').then(m => ({ default: m.AdminWorkspace })));
const CameraManager = lazy(() => import('./pages/Admin/Cameras/CameraManager').then(m => ({ default: m.CameraManager })));
const SegmentManager = lazy(() => import('./pages/Admin/Segments/SegmentManager').then(m => ({ default: m.SegmentManager })));
const Profile = lazy(() => import('./pages/Profile').then(m => ({ default: m.Profile })));
const RouteManager = lazy(() => import('./pages/Admin/Routes/RouteManager').then(m => ({ default: m.RouteManager })));

import { Login } from './pages/Login';
import { Register } from './pages/Register';
import { ProtectedRoute } from './components/ProtectedRoute';
import { RoleGuard } from './components/RoleGuard';
import { NotFound } from './pages/NotFound';
import { ErrorBoundary } from './components/ErrorBoundary';

const FallbackLoading = () => (
  <div className="flex-1 flex items-center justify-center min-h-[50vh]">
    <Spinner className="w-8 h-8 text-blue-500" />
  </div>
);

const Workspace = ({ children }: { children: React.ReactNode }) => (
  <ErrorBoundary>
    <Suspense fallback={<FallbackLoading />}>
      {children}
    </Suspense>
  </ErrorBoundary>
);

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        
        {/* Protected Application Shell */}
          <Route element={<ProtectedRoute />}>
            <Route element={<AppLayout />}>
              <Route path="/" element={<Navigate to="/dashboard" replace />} />
              <Route path="/dashboard" element={<Workspace><Dashboard /></Workspace>} />
              <Route path="/traffic" element={<Workspace><TrafficExplorer /></Workspace>} />
              <Route path="/predictions" element={<Workspace><PredictionCenter /></Workspace>} />
              <Route path="/routes" element={<Workspace><RouteIntelligence /></Workspace>} />
              <Route path="/alerts" element={<Workspace><AlertsWorkspace /></Workspace>} />
              <Route path="/notifications" element={<Workspace><Notifications /></Workspace>} />
              <Route path="/analytics" element={<Workspace><AnalyticsWorkspace /></Workspace>} />
              <Route path="/reports" element={<Workspace><ReportsWorkspace /></Workspace>} />
              <Route path="/profile" element={<Workspace><Profile /></Workspace>} />
              
              {/* Administration Routes (F9) */}
              <Route 
                path="/admin/*" 
                element={
                  <RoleGuard allowedRoles={['ADMIN']}>
                    <Workspace>
                      <AdminWorkspace />
                    </Workspace>
                  </RoleGuard>
                }
              >
                <Route path="cameras" element={<Workspace><CameraManager /></Workspace>} />
                <Route path="segments" element={<Workspace><SegmentManager /></Workspace>} />
                <Route path="routes" element={<Workspace><RouteManager /></Workspace>} />
                <Route index element={<Navigate to="cameras" replace />} />
              </Route>

              {/* 404 Fallback Route */}
              <Route path="*" element={<NotFound />} />
            </Route>
          </Route>
        </Routes>
      </BrowserRouter>
    );
  }

  export default App;
