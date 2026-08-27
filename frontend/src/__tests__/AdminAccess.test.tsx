import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import App from '../App';
import * as AuthContext from '../contexts/AuthContext';

// Mock map component to avoid WebGL errors
vi.mock('../components/ui/Map/BaseMap', () => ({
  BaseMap: ({ children }: any) => <div data-testid="mock-base-map">{children}</div>,
}));

// Mock query hooks to prevent network requests
vi.mock('../api/queries', async (importOriginal) => {
  const actual = await importOriginal();
  return {
    ...(actual as any),
    useCameras: () => ({ data: [], isLoading: false }),
    useSegments: () => ({ data: [], isLoading: false }),
    useRoutes: () => ({ data: [], isLoading: false }),
    // Mocks for dashboard/etc to prevent API calls
    useAnalyticsSummary: () => ({ data: null, isLoading: false }),
    useActiveAlerts: () => ({ data: [], isLoading: false }),
    useMapHeatmap: () => ({ data: [], isLoading: false }),
    useNotifications: () => ({ data: [], isLoading: false }),
    useAuthPing: () => ({ data: { status: 'ok' }, isLoading: false }),
  };
});

vi.mock('react-router-dom', async (importOriginal) => {
  const actual = await importOriginal();
  return {
    ...(actual as any),
    BrowserRouter: ({ children }: any) => <div>{children}</div>,
  };
});

import { QueryClient, QueryClientProvider } from '@tanstack/react-query';

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: false } }
});

describe('Admin Access Restrictions', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  const renderAppAtAdmin = () => {
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={['/admin/cameras']}>
          <App />
        </MemoryRouter>
      </QueryClientProvider>
    );
  };

  it('redirects unauthenticated users to login', () => {
    vi.spyOn(AuthContext, 'useAuth').mockReturnValue({
      user: null,
      role: null,
      isAuthenticated: false,
      isLoading: false,
      login: vi.fn(),
      register: vi.fn(),
      logout: vi.fn(),
    });

    renderAppAtAdmin();
    expect(screen.getAllByText(/sign in/i).length).toBeGreaterThan(0);
  });

  it('shows Access Denied for PUBLIC_USER', () => {
    vi.spyOn(AuthContext, 'useAuth').mockReturnValue({
      user: { id: '1', email: 'p@p.com', full_name: 'P', role: 'PUBLIC_USER', created_at: '', updated_at: '', is_active: true, is_verified: true },
      role: 'PUBLIC_USER',
      isAuthenticated: true,
      isLoading: false,
      login: vi.fn(),
      register: vi.fn(),
      logout: vi.fn(),
    });

    renderAppAtAdmin();
    expect(screen.getByText('Access Denied')).toBeInTheDocument();
    expect(screen.queryByText('Administration')).not.toBeInTheDocument();
  });

  it('shows Access Denied for TRAFFIC_CONTROLLER', () => {
    vi.spyOn(AuthContext, 'useAuth').mockReturnValue({
      user: { id: '2', email: 't@t.com', full_name: 'T', role: 'TRAFFIC_CONTROLLER', created_at: '', updated_at: '', is_active: true, is_verified: true },
      role: 'TRAFFIC_CONTROLLER',
      isAuthenticated: true,
      isLoading: false,
      login: vi.fn(),
      register: vi.fn(),
      logout: vi.fn(),
    });

    renderAppAtAdmin();
    expect(screen.getByText('Access Denied')).toBeInTheDocument();
  });

  it('allows ADMIN to access administration', () => {
    vi.spyOn(AuthContext, 'useAuth').mockReturnValue({
      user: { id: '3', email: 'a@a.com', full_name: 'A', role: 'ADMIN', created_at: '', updated_at: '', is_active: true, is_verified: true },
      role: 'ADMIN',
      isAuthenticated: true,
      isLoading: false,
      login: vi.fn(),
      register: vi.fn(),
      logout: vi.fn(),
    });

    renderAppAtAdmin();
    
    // Header check
    expect(screen.getAllByText('Administration').length).toBeGreaterThan(0);
    
    // Sub-nav check
    expect(screen.getAllByRole('link', { name: /cameras/i }).length).toBeGreaterThan(0);
  });
});
