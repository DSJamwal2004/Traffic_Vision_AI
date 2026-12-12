import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { AuthProvider } from '../contexts/AuthContext';
import { ProtectedRoute } from '../components/ProtectedRoute';
import { RoleGuard } from '../components/RoleGuard';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { authStorage } from '../api/auth-storage';
import { userApi } from '../api/auth';
import { ApiClientError } from '../api/client';
import type { UserRead } from '../api/models';
import { authEvents } from '../api/auth-events';
import { act } from '@testing-library/react';

// Mock dependencies
vi.mock('../api/auth');
vi.mock('../api/auth-storage');

const mockUser: UserRead = {
  id: '1',
  full_name: 'Test User',
  email: 'test@example.com',
  role: 'PUBLIC_USER' as const,
  is_active: true,
  is_verified: true,
  created_at: '2025-01-01',
  updated_at: '2025-01-01'
};

const createTestQueryClient = () => new QueryClient({
  defaultOptions: {
    queries: {
      retry: false,
    },
  },
});

function renderWithProviders(ui: React.ReactElement, initialRoute = '/') {
  const queryClient = createTestQueryClient();
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[initialRoute]}>
        <AuthProvider>
          {ui}
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe('Authentication & Session Management', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    (authStorage.hasToken as any).mockReturnValue(false);
  });

  describe('Session Restoration', () => {
    it('restores session when token exists', async () => {
      (authStorage.hasToken as any).mockReturnValue(true);
      (userApi.getMe as any).mockResolvedValue(mockUser);

      renderWithProviders(
        <Routes>
          <Route path="/" element={<ProtectedRoute />}>
            <Route index element={<div>Protected Content</div>} />
          </Route>
        </Routes>
      );

      expect(screen.getByText('Restoring session...')).toBeInTheDocument();
      
      await waitFor(() => {
        expect(screen.getByText('Protected Content')).toBeInTheDocument();
      });
      expect(userApi.getMe).toHaveBeenCalledTimes(1);
    });

    it('clears session on 401 and redirects to login', async () => {
      (authStorage.hasToken as any).mockReturnValue(true);
      const error401 = new ApiClientError({ status: 401, message: 'Unauthorized' });
      (userApi.getMe as any).mockRejectedValue(error401);

      renderWithProviders(
        <Routes>
          <Route path="/" element={<ProtectedRoute />}>
            <Route index element={<div>Protected Content</div>} />
          </Route>
          <Route path="/login" element={<div>Login Page</div>} />
        </Routes>
      );

      await waitFor(() => {
        expect(screen.getByText('Login Page')).toBeInTheDocument();
      });
      // In actual app, the ApiClient would call authStorage.removeToken(), but here we test the redirect
    });
  });

  describe('Route Protection', () => {
    it('redirects unauthenticated users', async () => {
      (authStorage.hasToken as any).mockReturnValue(false);

      renderWithProviders(
        <Routes>
          <Route path="/" element={<ProtectedRoute />}>
            <Route index element={<div>Protected Content</div>} />
          </Route>
          <Route path="/login" element={<div>Login Page</div>} />
        </Routes>
      );

      await waitFor(() => {
        expect(screen.getByText('Login Page')).toBeInTheDocument();
      });
      expect(screen.queryByText('Protected Content')).not.toBeInTheDocument();
    });
  });

  describe('RoleGuard', () => {
    it('allows authorized roles', async () => {
      (authStorage.hasToken as any).mockReturnValue(true);
      (userApi.getMe as any).mockResolvedValue({ ...mockUser, role: 'ADMIN' });

      renderWithProviders(
        <Routes>
          <Route path="/" element={<ProtectedRoute />}>
            <Route index element={
              <RoleGuard allowedRoles={['ADMIN', 'TRAFFIC_CONTROLLER']}>
                <div>Admin Content</div>
              </RoleGuard>
            } />
          </Route>
        </Routes>
      );

      await waitFor(() => {
        expect(screen.getByText('Admin Content')).toBeInTheDocument();
      });
    });

    it('blocks unauthorized roles with Access Denied (403 behavior)', async () => {
      (authStorage.hasToken as any).mockReturnValue(true);
      (userApi.getMe as any).mockResolvedValue({ ...mockUser, role: 'PUBLIC_USER' });

      renderWithProviders(
        <Routes>
          <Route path="/" element={<ProtectedRoute />}>
            <Route index element={
              <RoleGuard allowedRoles={['ADMIN', 'TRAFFIC_CONTROLLER']}>
                <div>Admin Content</div>
              </RoleGuard>
            } />
          </Route>
        </Routes>
      );

      await waitFor(() => {
        expect(screen.getByText('Access Denied')).toBeInTheDocument();
      });
      expect(screen.queryByText('Admin Content')).not.toBeInTheDocument();
    });
  });
  describe('Session expiry', () => {
    it('sends the user to sign in when the API reports the session expired', async () => {
      (authStorage.hasToken as any).mockReturnValue(true);
      (userApi.getMe as any).mockResolvedValue(mockUser);

      renderWithProviders(
        <Routes>
          <Route path="/login" element={<div>Login Page</div>} />
          <Route element={<ProtectedRoute />}>
            <Route path="/dashboard" element={<div>Dashboard Content</div>} />
          </Route>
        </Routes>,
        '/dashboard'
      );
      await waitFor(() => expect(screen.getByText('Dashboard Content')).toBeInTheDocument());

      // The API client emits this after a 401 with a stored token.
      (authStorage.hasToken as any).mockReturnValue(false);
      act(() => authEvents.emitUnauthorized());

      await waitFor(() => expect(screen.getByText('Login Page')).toBeInTheDocument());
      expect(screen.queryByText('Dashboard Content')).not.toBeInTheDocument();
    });
  });
});
