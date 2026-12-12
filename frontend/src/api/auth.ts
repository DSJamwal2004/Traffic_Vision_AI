import { apiClient } from './client';
import type { UserRead, TokenResponse } from './models';
import type { LoginRequest, RegisterRequest } from './auth-requests';

export const authApi = {
  login: (data: LoginRequest) => apiClient.post<TokenResponse>('/api/v1/auth/login', data),
  register: (data: RegisterRequest) => apiClient.post<UserRead>('/api/v1/auth/register', data),
  logout: () => apiClient.post<{ message: string }>('/api/v1/auth/logout'),
};

/** Body of PUT /api/v1/users/me. `current_password` is required with `password` (AUDIT-016). */
export interface UserUpdateRequest {
  full_name?: string;
  password?: string;
  current_password?: string;
}

export const userApi = {
  getMe: () => apiClient.get<UserRead>('/api/v1/users/me'),
  updateMe: (data: UserUpdateRequest) => apiClient.put<UserRead>('/api/v1/users/me', data),
};
