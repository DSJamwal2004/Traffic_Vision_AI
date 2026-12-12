/**
 * Tests for the central API client (AUDIT-001).
 *
 * Covers base URL resolution, URL normalisation, auth headers, query strings,
 * 204 handling, non-JSON responses, network errors and HTTP error responses.
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import {
  apiClient,
  ApiClientError,
  CLIENT_ERROR_CODES,
  normalizeBaseUrl,
  resolveApiUrl,
} from '../client';
import { authApi } from '../auth';
import { authStorage } from '../auth-storage';
import { authEvents } from '../auth-events';

const jsonResponse = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });

let fetchMock: ReturnType<typeof vi.fn>;

/** Await a promise that must reject and return its ApiClientError. */
async function captureError(promise: Promise<unknown>): Promise<ApiClientError> {
  try {
    await promise;
  } catch (error) {
    expect(error).toBeInstanceOf(ApiClientError);
    return error as ApiClientError;
  }
  throw new Error('Expected the request to be rejected');
}

const lastUrl = () => fetchMock.mock.calls[fetchMock.mock.calls.length - 1][0] as string;
const lastInit = () => fetchMock.mock.calls[fetchMock.mock.calls.length - 1][1] as RequestInit;

beforeEach(() => {
  fetchMock = vi.fn();
  vi.stubGlobal('fetch', fetchMock);
  localStorage.clear();
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe('resolveApiUrl / normalizeBaseUrl', () => {
  it('keeps relative paths when no base URL is configured (dev proxy)', () => {
    expect(resolveApiUrl('/api/v1/segments', '')).toBe('/api/v1/segments');
  });

  it('prefixes the configured base URL', () => {
    expect(resolveApiUrl('/api/v1/segments', 'https://api.example.test')).toBe(
      'https://api.example.test/api/v1/segments',
    );
  });

  it('normalises trailing and leading slashes to exactly one', () => {
    expect(resolveApiUrl('/api/v1/segments', 'https://api.example.test///')).toBe(
      'https://api.example.test/api/v1/segments',
    );
    expect(resolveApiUrl('api/v1/segments', 'https://api.example.test')).toBe(
      'https://api.example.test/api/v1/segments',
    );
    expect(resolveApiUrl('//api/v1/segments', 'https://api.example.test/')).toBe(
      'https://api.example.test/api/v1/segments',
    );
  });

  it('supports a base URL that contains a path prefix', () => {
    expect(resolveApiUrl('/api/v1/users/me', 'https://example.test/backend/')).toBe(
      'https://example.test/backend/api/v1/users/me',
    );
  });

  it('preserves query strings', () => {
    expect(
      resolveApiUrl('/api/v1/routes/compare?route_ids=a&route_ids=b', 'https://api.example.test'),
    ).toBe('https://api.example.test/api/v1/routes/compare?route_ids=a&route_ids=b');
  });

  it('leaves absolute endpoints untouched', () => {
    expect(resolveApiUrl('https://other.test/x', 'https://api.example.test')).toBe('https://other.test/x');
  });

  it('treats whitespace-only and undefined base URLs as empty', () => {
    expect(normalizeBaseUrl('   ')).toBe('');
    expect(normalizeBaseUrl(undefined)).toBe('');
    expect(normalizeBaseUrl(' https://a.test/ ')).toBe('https://a.test');
  });
});

describe('apiClient request URL', () => {
  it('uses relative URLs when VITE_API_BASE_URL is not set', async () => {
    vi.stubEnv('VITE_API_BASE_URL', '');
    fetchMock.mockResolvedValue(jsonResponse({ ok: true }));
    await apiClient.get('/api/v1/analytics/summary');
    expect(lastUrl()).toBe('/api/v1/analytics/summary');
  });

  it('uses the configured backend origin when VITE_API_BASE_URL is set', async () => {
    vi.stubEnv('VITE_API_BASE_URL', 'https://api.example.test/');
    fetchMock.mockResolvedValue(jsonResponse({ ok: true }));
    await apiClient.get('/api/v1/analytics/summary?from_dt=2026-01-01T00%3A00%3A00Z');
    expect(lastUrl()).toBe('https://api.example.test/api/v1/analytics/summary?from_dt=2026-01-01T00%3A00%3A00Z');
  });

  it('routes authentication requests through the same base URL', async () => {
    vi.stubEnv('VITE_API_BASE_URL', 'https://api.example.test');
    fetchMock.mockResolvedValue(jsonResponse({ access_token: 't', token_type: 'bearer', expires_in: 1800 }));
    await authApi.login({ email: 'a@example.test', password: 'Passw0rd1' });
    expect(lastUrl()).toBe('https://api.example.test/api/v1/auth/login');
    expect(lastInit().method).toBe('POST');
    expect(lastInit().body).toBe(JSON.stringify({ email: 'a@example.test', password: 'Passw0rd1' }));
  });

  it('attaches the bearer token and JSON headers', async () => {
    authStorage.setToken('abc.def.ghi');
    fetchMock.mockResolvedValue(jsonResponse([]));
    await apiClient.get('/api/v1/segments');
    const headers = new Headers(lastInit().headers);
    expect(headers.get('Authorization')).toBe('Bearer abc.def.ghi');
    expect(headers.get('Accept')).toBe('application/json');
    expect(headers.get('Content-Type')).toBe('application/json');
  });
});

describe('apiClient response handling', () => {
  it('returns parsed JSON for successful responses', async () => {
    fetchMock.mockResolvedValue(jsonResponse({ value: 42 }));
    await expect(apiClient.get('/api/v1/x')).resolves.toEqual({ value: 42 });
  });

  it('returns null for 204 No Content', async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }));
    await expect(apiClient.delete('/api/v1/cameras/1')).resolves.toBeNull();
  });

  it('rejects an HTML 200 response (e.g. SPA fallback) instead of treating it as data', async () => {
    fetchMock.mockResolvedValue(
      new Response('<!doctype html><html><body>app</body></html>', {
        status: 200,
        headers: { 'Content-Type': 'text/html; charset=utf-8' },
      }),
    );
    const error = await captureError(apiClient.get('/api/v1/segments'));
    expect(error).toBeInstanceOf(ApiClientError);
    expect(error.code).toBe(CLIENT_ERROR_CODES.INVALID_RESPONSE);
    expect(error.status).toBe(200);
    expect(error.message).not.toContain('<html');
  });

  it('rejects a JSON content-type with an invalid JSON body', async () => {
    fetchMock.mockResolvedValue(
      new Response('not json', { status: 200, headers: { 'Content-Type': 'application/json' } }),
    );
    const error = await captureError(apiClient.get('/api/v1/segments'));
    expect(error.code).toBe(CLIENT_ERROR_CODES.INVALID_RESPONSE);
  });

  it('maps network failures to status 0 / NETWORK_ERROR', async () => {
    fetchMock.mockRejectedValue(new TypeError('Failed to fetch'));
    const error = await captureError(apiClient.get('/api/v1/segments'));
    expect(error).toBeInstanceOf(ApiClientError);
    expect(error.status).toBe(0);
    expect(error.code).toBe(CLIENT_ERROR_CODES.NETWORK_ERROR);
  });

  it('surfaces backend JSON error details and error codes for 4xx', async () => {
    fetchMock.mockResolvedValue(
      jsonResponse({ detail: 'Segment not found.', error_code: 'SEGMENT_NOT_FOUND', request_id: 'r1' }, 404),
    );
    const error = await captureError(apiClient.get('/api/v1/segments/1'));
    expect(error.status).toBe(404);
    expect(error.message).toBe('Segment not found.');
    expect(error.code).toBe('SEGMENT_NOT_FOUND');
    expect((error.detail as { request_id: string }).request_id).toBe('r1');
  });

  it('does not expose non-JSON 5xx bodies', async () => {
    fetchMock.mockResolvedValue(
      new Response('<html>Traceback: secret internals</html>', {
        status: 502,
        statusText: 'Bad Gateway',
        headers: { 'Content-Type': 'text/html' },
      }),
    );
    const error = await captureError(apiClient.get('/api/v1/segments'));
    expect(error.status).toBe(502);
    expect(error.message).toBe('Bad Gateway');
    expect(error.message).not.toContain('secret');
    expect(error.detail).toBeNull();
  });

  it('falls back to a generic message when the error detail is not a string', async () => {
    fetchMock.mockResolvedValue(jsonResponse({ detail: [{ msg: 'x' }] }, 422));
    const error = await captureError(apiClient.post('/api/v1/auth/register', {}));
    expect(error.status).toBe(422);
    expect(typeof error.message).toBe('string');
  });

  it('keeps the 401 logout behaviour when a token was present', async () => {
    authStorage.setToken('expired');
    const listener = vi.fn();
    const unsubscribe = authEvents.subscribe(listener);
    fetchMock.mockResolvedValue(jsonResponse({ detail: 'Access token has expired.' }, 401));
    await apiClient.get('/api/v1/users/me').catch(() => undefined);
    expect(authStorage.getToken()).toBeNull();
    expect(listener).toHaveBeenCalledTimes(1);
    unsubscribe();
  });

  it('ends the session when the account was deactivated while signed in', async () => {
    authStorage.setToken('valid-but-deactivated');
    const listener = vi.fn();
    const unsubscribe = authEvents.subscribe(listener);
    fetchMock.mockResolvedValue(
      jsonResponse({ detail: 'This account has been deactivated.', error_code: 'ACCOUNT_INACTIVE' }, 403),
    );
    const error = await captureError(apiClient.get('/api/v1/users/me'));
    expect(error.status).toBe(403);
    expect(authStorage.getToken()).toBeNull();
    expect(listener).toHaveBeenCalledTimes(1);
    unsubscribe();
  });

  it('keeps the session on an ordinary 403 (missing permission)', async () => {
    authStorage.setToken('valid');
    const listener = vi.fn();
    const unsubscribe = authEvents.subscribe(listener);
    fetchMock.mockResolvedValue(jsonResponse({ detail: 'Insufficient permissions.', error_code: 'FORBIDDEN' }, 403));
    await captureError(apiClient.get('/api/v1/analytics/reports'));
    expect(authStorage.getToken()).toBe('valid');
    expect(listener).not.toHaveBeenCalled();
    authStorage.removeToken();
    unsubscribe();
  });

  it('does not emit a logout event for 401 without a token', async () => {
    const listener = vi.fn();
    const unsubscribe = authEvents.subscribe(listener);
    fetchMock.mockResolvedValue(jsonResponse({ detail: 'Invalid email or password.' }, 401));
    const error = await captureError(apiClient.post('/api/v1/auth/login', {}));
    expect(error.status).toBe(401);
    expect(listener).not.toHaveBeenCalled();
    unsubscribe();
  });
});
