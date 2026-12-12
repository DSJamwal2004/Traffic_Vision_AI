import { createContext, useContext, useEffect, useState } from 'react';
import type { ReactNode } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { authApi, userApi } from '../api/auth';
import type { UserRead, UserRole } from '../api/models';
import type { LoginRequest, RegisterRequest } from '../api/auth-requests';
import { authStorage } from '../api/auth-storage';
import { authEvents } from '../api/auth-events';

interface AuthContextType {
  user: UserRead | null;
  role: UserRole | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (data: LoginRequest) => Promise<void>;
  register: (data: RegisterRequest) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [authInitialized, setAuthInitialized] = useState(false);
  // Mirrors whether a token is stored, as React state: clearing the token and
  // the query cache alone does not re-render, which left the app looking signed
  // in (and polling without credentials) after the session expired.
  const [hasSession, setHasSession] = useState(() => authStorage.hasToken());

  const {
    data: user,
    isLoading: isUserLoading,
    error: userError,
  } = useQuery({
    queryKey: ['user', 'me'],
    queryFn: () => userApi.getMe(),
    enabled: hasSession,
    retry: false, // Do not retry on failure (e.g. 401)
    staleTime: 5 * 60 * 1000, // 5 minutes
  });

  useEffect(() => {
    if (!authStorage.hasToken() || user || userError) {
      setAuthInitialized(true);
    }
  }, [user, userError]);

  useEffect(() => {
    const unsubscribe = authEvents.subscribe(() => {
      // Clear token first to ensure any subsequent renders know we are logged out
      authStorage.removeToken();
      // Remove the specific query from cache instead of resetting it (which triggers a refetch)
      queryClient.removeQueries({ queryKey: ['user', 'me'] });
      // Clear the rest of the cache
      queryClient.clear();
      // Ensure we are marked as initialized so we don't get stuck in a loading state
      setAuthInitialized(true);
      setHasSession(false);
    });
    return unsubscribe;
  }, [queryClient]);

  const loginMutation = useMutation({
    mutationFn: authApi.login,
    onSuccess: (data) => {
      authStorage.setToken(data.access_token);
      setHasSession(true);
      queryClient.invalidateQueries({ queryKey: ['user', 'me'] });
    },
  });

  const registerMutation = useMutation({
    mutationFn: authApi.register,
    // The backend register doesn't return a token, it returns a UserRead.
    // The user must still login after register, unless we auto-login, but let's follow backend contract.
  });

  const logoutMutation = useMutation({
    mutationFn: authApi.logout,
    onSettled: () => {
      authStorage.removeToken();
      setHasSession(false);
      queryClient.clear(); // Clear all queries on logout for safety
    },
  });

  const login = async (data: LoginRequest) => {
    await loginMutation.mutateAsync(data);
  };

  const register = async (data: RegisterRequest) => {
    await registerMutation.mutateAsync(data);
  };

  const logout = async () => {
    try {
      if (authStorage.hasToken()) {
        await logoutMutation.mutateAsync();
      }
    } catch (e) {
      // Even if API call fails (e.g., token already invalid), clear local session safely
      authStorage.removeToken();
      setHasSession(false);
      queryClient.clear();
    }
  };

  // If the query is disabled because there is no token, isUserLoading is true in v5 if it's pending.
  // We must ensure that if we don't have a token, we are NOT loading.
  const isCurrentlyLoading = hasSession ? isUserLoading : false;
  const isLoading = isCurrentlyLoading || !authInitialized;
  const isAuthenticated = hasSession && !!user;
  const role = isAuthenticated ? user?.role || null : null;

  return (
    <AuthContext.Provider value={{ user: isAuthenticated ? user || null : null, role, isAuthenticated, isLoading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}
