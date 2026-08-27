import { apiClient } from './client';
import type { UserRead, TokenResponse } from './models';
import type { LoginRequest, RegisterRequest } from './auth-requests';

export const authApi = {
  login: (data: LoginRequest) => apiClient.post<TokenResponse>('/api/v1/auth/login', data),
  register: (data: RegisterRequest) => apiClient.post<UserRead>('/api/v1/auth/register', data),
  logout: () => apiClient.post<{ message: string }>('/api/v1/auth/logout'),
};

export const userApi = {
  getMe: () => apiClient.get<UserRead>('/api/v1/users/me'),
};
