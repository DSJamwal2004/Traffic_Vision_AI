/**
 * api/client.ts
 *
 * Centralized native fetch API client.
 * Handles API base URL resolution, authentication headers, JSON
 * serialization/deserialization and error parsing.
 *
 * Base URL (AUDIT-001):
 *   - `VITE_API_BASE_URL` unset or empty  -> relative URLs (`/api/v1/...`). In
 *     development these are forwarded by the Vite dev-server proxy
 *     (see vite.config.ts); in production they hit the same origin, which only
 *     works behind a reverse proxy that routes `/api` to the backend.
 *   - `VITE_API_BASE_URL=https://backend.example.com` -> absolute URLs on that
 *     origin. Required when the SPA and the API are hosted on different origins
 *     (e.g. Vercel + Render). The value is inlined at build time by Vite.
 *
 * Pages and hooks keep passing `/api/v1/...` paths; only this module knows the
 * backend origin.
 */

import { authStorage } from './auth-storage';
import { authEvents } from './auth-events';

export interface ApiError {
  status: number;
  message: string;
  detail?: any;
  /** Machine-readable error code (backend `error_code`, or a client-side code). */
  code?: string;
}

export class ApiClientError extends Error {
  status: number;
  detail?: any;
  code?: string;

  constructor(error: ApiError) {
    super(error.message);
    this.name = 'ApiClientError';
    this.status = error.status;
    this.detail = error.detail;
    this.code = error.code;
  }
}

/** Client-side error codes (backend codes are passed through unchanged). */
export const CLIENT_ERROR_CODES = {
  NETWORK_ERROR: 'NETWORK_ERROR',
  INVALID_RESPONSE: 'INVALID_RESPONSE',
  HTTP_ERROR: 'HTTP_ERROR',
} as const;

const ABSOLUTE_URL = /^[a-z][a-z\d+\-.]*:\/\//i;

/**
 * Normalise a configured base URL: trims whitespace and trailing slashes.
 * Returns '' when no base URL is configured.
 */
export function normalizeBaseUrl(baseUrl: string | undefined | null): string {
  return (baseUrl ?? '').trim().replace(/\/+$/, '');
}

/** The API base URL configured for this build ('' = same origin / dev proxy). */
export function getApiBaseUrl(): string {
  return normalizeBaseUrl(import.meta.env.VITE_API_BASE_URL);
}

/**
 * Build the request URL for an API endpoint.
 *
 * - Absolute endpoints (`https://...`) are returned unchanged.
 * - Otherwise exactly one `/` joins the base URL and the endpoint path.
 * - Query strings and fragments are preserved verbatim.
 */
export function resolveApiUrl(endpoint: string, baseUrl: string = getApiBaseUrl()): string {
  if (ABSOLUTE_URL.test(endpoint)) {
    return endpoint;
  }
  const base = normalizeBaseUrl(baseUrl);
  const path = `/${endpoint.replace(/^\/+/, '')}`;
  return `${base}${path}`;
}

function isJsonContentType(contentType: string | null): boolean {
  if (!contentType) return false;
  const mime = contentType.split(';')[0].trim().toLowerCase();
  return mime === 'application/json' || mime.endsWith('+json');
}

/** Read a JSON body; returns `undefined` for an empty body and throws on invalid JSON. */
async function readJsonBody(response: Response): Promise<unknown> {
  const text = await response.text();
  if (text.trim() === '') return undefined;
  return JSON.parse(text);
}

function invalidResponseError(status: number): ApiClientError {
  // The body is deliberately NOT included: it is usually an HTML page (e.g. an
  // SPA fallback or proxy error page) and must not be surfaced to the UI.
  return new ApiClientError({
    status,
    message:
      'Received an unexpected non-JSON response from the API. ' +
      'Check that VITE_API_BASE_URL points to the backend.',
    code: CLIENT_ERROR_CODES.INVALID_RESPONSE,
  });
}

/**
 * Base fetch wrapper
 */
async function fetchClient<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
  return (await fetchWithResponse<T>(endpoint, options)).data;
}

/** A list page plus the server's total match count (X-Total-Count). */
export interface PagedResult<T> {
  items: T[];
  total: number;
}

/**
 * Parse X-Total-Count. Returns null when the header is missing or invalid so
 * callers never present a guessed total as authoritative.
 */
export function parseTotalCount(value: string | null): number | null {
  if (value === null || !/^\d+$/.test(value.trim())) return null;
  return Number(value.trim());
}

async function fetchWithResponse<T>(
  endpoint: string,
  options: RequestInit = {},
): Promise<{ data: T; headers: Headers }> {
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
    response = await fetch(resolveApiUrl(endpoint), config);
  } catch (error: any) {
    throw new ApiClientError({
      status: 0,
      message: error?.message || 'Network error',
      code: CLIENT_ERROR_CODES.NETWORK_ERROR,
    });
  }

  if (!response.ok) {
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

    let errorMessage = response.statusText || `Request failed with status ${response.status}`;
    let errorDetail: any = null;
    let errorCode: string = CLIENT_ERROR_CODES.HTTP_ERROR;

    if (isJsonContentType(response.headers.get('Content-Type'))) {
      try {
        const errorData: any = await readJsonBody(response);
        if (errorData && typeof errorData === 'object') {
          const candidate = errorData.detail ?? errorData.message;
          if (typeof candidate === 'string' && candidate.trim() !== '') {
            errorMessage = candidate;
          }
          if (typeof errorData.error_code === 'string') {
            errorCode = errorData.error_code;
          }
          errorDetail = errorData;
        }
      } catch {
        // Malformed JSON error body: keep the generic status message.
      }
    }
    // Non-JSON error bodies (HTML error pages, plain text) are never surfaced.

    // An administrator deactivated this account while it was signed in: the
    // session is over, exactly as for an expired token (401).
    if (response.status === 403 && errorCode === 'ACCOUNT_INACTIVE' && authStorage.getToken()) {
      authStorage.removeToken();
      authEvents.emitUnauthorized();
    }

    throw new ApiClientError({
      status: response.status,
      message: errorMessage,
      detail: errorDetail,
      code: errorCode,
    });
  }

  // Handle empty success responses
  if (response.status === 204 || response.status === 205) {
    return { data: null as unknown as T, headers: response.headers };
  }

  const contentType = response.headers.get('Content-Type');
  if (!isJsonContentType(contentType)) {
    // An empty body with no content type is treated like 204.
    const text = await response.text();
    if (text.trim() === '' && !contentType) {
      return { data: null as unknown as T, headers: response.headers };
    }
    throw invalidResponseError(response.status);
  }

  try {
    const body = await readJsonBody(response);
    return { data: (body === undefined ? null : body) as T, headers: response.headers };
  } catch {
    throw invalidResponseError(response.status);
  }
}

export const apiClient = {
  get: <T>(endpoint: string, options?: Omit<RequestInit, 'method'>) =>
    fetchClient<T>(endpoint, { ...options, method: 'GET' }),

  /** GET a list endpoint that reports its total match count in X-Total-Count. */
  getPage: async <T>(endpoint: string, options?: Omit<RequestInit, 'method'>): Promise<PagedResult<T>> => {
    const { data, headers } = await fetchWithResponse<T[]>(endpoint, { ...options, method: 'GET' });
    const items = Array.isArray(data) ? data : [];
    const total = parseTotalCount(headers.get('X-Total-Count'));
    if (total === null) {
      throw new ApiClientError({
        status: 200,
        message: 'The server did not report a total count for this list.',
        code: CLIENT_ERROR_CODES.INVALID_RESPONSE,
      });
    }
    return { items, total };
  },

  post: <T>(endpoint: string, data?: any, options?: Omit<RequestInit, 'method' | 'body'>) =>
    fetchClient<T>(endpoint, { ...options, method: 'POST', body: data ? JSON.stringify(data) : undefined }),

  put: <T>(endpoint: string, data?: any, options?: Omit<RequestInit, 'method' | 'body'>) =>
    fetchClient<T>(endpoint, { ...options, method: 'PUT', body: data ? JSON.stringify(data) : undefined }),

  patch: <T>(endpoint: string, data?: any, options?: Omit<RequestInit, 'method' | 'body'>) =>
    fetchClient<T>(endpoint, { ...options, method: 'PATCH', body: data ? JSON.stringify(data) : undefined }),

  delete: <T>(endpoint: string, options?: Omit<RequestInit, 'method'>) =>
    fetchClient<T>(endpoint, { ...options, method: 'DELETE' }),
};
