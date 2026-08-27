/**
 * api/client.ts
 * 
 * Centralized native fetch API client.
 * Handles authentication headers, JSON serialization/deserialization,
 * error parsing, and request-id injection.
 */

import { authStorage } from './auth-storage';
import { authEvents } from './auth-events';

export interface ApiError {
  status: number;
  message: string;
  detail?: any;
}

export class ApiClientError extends Error {
  status: number;
  detail?: any;

  constructor(error: ApiError) {
    super(error.message);
    this.name = 'ApiClientError';
    this.status = error.status;
    this.detail = error.detail;
  }
}

/**
 * Base fetch wrapper
 */
async function fetchClient<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
  const token = authStorage.getToken();
  
  const headers = new Headers(options.headers);
  if (!headers.has('Content-Type') && !(options.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json');
  }
  if (!headers.has('Accept')) {
    headers.set('Accept', 'application/json');
  }
  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  }
  
  const config: RequestInit = {
    ...options,
    headers,
  };

  let response: Response;
  try {
    response = await fetch(endpoint, config);
  } catch (error: any) {
    throw new ApiClientError({
      status: 0,
      message: error.message || 'Network error',
    });
  }

  if (!response.ok) {
    let errorMessage = response.statusText;
    let errorDetail = null;

    if (response.status === 401) {
      // Only trigger the global logout flow if we actually had a token.
      // This prevents endless loops if mounted queries refetch without a token
      // before the router has a chance to unmount them.
      const hadToken = !!authStorage.getToken();
      if (hadToken) {
        authStorage.removeToken();
        authEvents.emitUnauthorized();
      }
    }

    try {
      const errorData = await response.json();
      errorMessage = errorData.detail || errorData.message || errorMessage;
      errorDetail = errorData;
    } catch (e) {
      // Non-JSON response
    }

    throw new ApiClientError({
      status: response.status,
      message: errorMessage,
      detail: errorDetail
    });
  }

  // Handle 204 No Content
  if (response.status === 204) {
    return null as unknown as T;
  }

  return response.json() as Promise<T>;
}

export const apiClient = {
  get: <T>(endpoint: string, options?: Omit<RequestInit, 'method'>) => 
    fetchClient<T>(endpoint, { ...options, method: 'GET' }),
    
  post: <T>(endpoint: string, data?: any, options?: Omit<RequestInit, 'method' | 'body'>) => 
    fetchClient<T>(endpoint, { ...options, method: 'POST', body: data ? JSON.stringify(data) : undefined }),
    
  put: <T>(endpoint: string, data?: any, options?: Omit<RequestInit, 'method' | 'body'>) => 
    fetchClient<T>(endpoint, { ...options, method: 'PUT', body: data ? JSON.stringify(data) : undefined }),
    
  patch: <T>(endpoint: string, data?: any, options?: Omit<RequestInit, 'method' | 'body'>) => 
    fetchClient<T>(endpoint, { ...options, method: 'PATCH', body: data ? JSON.stringify(data) : undefined }),
    
  delete: <T>(endpoint: string, options?: Omit<RequestInit, 'method'>) => 
    fetchClient<T>(endpoint, { ...options, method: 'DELETE' }),
};
