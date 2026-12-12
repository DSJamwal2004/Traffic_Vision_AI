/**
 * AUDIT-018: server-side alert filtering and pagination helpers.
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { apiClient, ApiClientError, CLIENT_ERROR_CODES, parseTotalCount } from '../client';
import { buildAlertsQuery } from '../alerts-query';

let fetchMock: ReturnType<typeof vi.fn>;

const page = (body: unknown, total?: string) =>
  new Response(JSON.stringify(body), {
    status: 200,
    headers: {
      'Content-Type': 'application/json',
      ...(total === undefined ? {} : { 'X-Total-Count': total }),
    },
  });

beforeEach(() => {
  fetchMock = vi.fn();
  vi.stubGlobal('fetch', fetchMock);
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('buildAlertsQuery', () => {
  it('omits empty filters', () => {
    expect(buildAlertsQuery(null)).toBe('/api/v1/alerts');
    expect(buildAlertsQuery(undefined, { status: '', severity: '', alertType: '' })).toBe('/api/v1/alerts');
  });

  it('sends every filter, skip and limit to the server', () => {
    const url = buildAlertsQuery('seg-1', { status: 'ACTIVE', severity: 'HIGH', alertType: 'ACCIDENT', limit: 50 }, 100);
    const params = new URL(url, 'http://x').searchParams;
    expect(params.get('segment_id')).toBe('seg-1');
    expect(params.get('status')).toBe('ACTIVE');
    expect(params.get('severity')).toBe('HIGH');
    expect(params.get('alert_type')).toBe('ACCIDENT');
    expect(params.get('skip')).toBe('100');
    expect(params.get('limit')).toBe('50');
  });

  it('does not send skip=0', () => {
    expect(buildAlertsQuery(null, { status: 'ACTIVE', limit: 5 }, 0)).toBe('/api/v1/alerts?status=ACTIVE&limit=5');
  });
});

describe('parseTotalCount', () => {
  it('accepts non-negative integers only', () => {
    expect(parseTotalCount('0')).toBe(0);
    expect(parseTotalCount(' 42 ')).toBe(42);
    expect(parseTotalCount(null)).toBeNull();
    expect(parseTotalCount('')).toBeNull();
    expect(parseTotalCount('-1')).toBeNull();
    expect(parseTotalCount('3.5')).toBeNull();
    expect(parseTotalCount('abc')).toBeNull();
  });
});

describe('apiClient.getPage', () => {
  it('returns the items and the server total', async () => {
    fetchMock.mockResolvedValueOnce(page([{ id: 'a' }, { id: 'b' }], '137'));
    const result = await apiClient.getPage<{ id: string }>('/api/v1/alerts?limit=2');
    expect(result).toEqual({ items: [{ id: 'a' }, { id: 'b' }], total: 137 });
  });

  it('refuses to invent a total when the header is missing', async () => {
    fetchMock.mockResolvedValueOnce(page([{ id: 'a' }]));
    let caught: unknown;
    try {
      await apiClient.getPage('/api/v1/alerts');
    } catch (error) {
      caught = error;
    }
    expect(caught).toBeInstanceOf(ApiClientError);
    expect((caught as ApiClientError).code).toBe(CLIENT_ERROR_CODES.INVALID_RESPONSE);
  });

  it('keeps plain get() returning only the body', async () => {
    fetchMock.mockResolvedValueOnce(page([{ id: 'a' }], '1'));
    expect(await apiClient.get('/api/v1/alerts')).toEqual([{ id: 'a' }]);
  });
});
