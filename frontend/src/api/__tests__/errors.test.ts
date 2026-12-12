/**
 * Backend error parsing for forms (discrepancy fix: forms read an axios-style
 * shape that our fetch client never produces).
 */
import { describe, it, expect } from 'vitest';
import { ApiClientError } from '../client';
import { errorMessage, fieldErrorsFrom } from '../errors';

const validation = new ApiClientError({
  status: 422,
  message: 'Request validation failed.',
  code: 'VALIDATION_ERROR',
  detail: {
    detail: 'Request validation failed.',
    error_code: 'VALIDATION_ERROR',
    errors: [
      { field: 'body -> name', message: 'String should have at least 2 characters', type: 'string_too_short' },
      { field: 'body -> speed_limit_kmh', message: 'Value error, must be positive', type: 'value_error' },
      { field: 'body', message: 'Field required', type: 'missing' },
    ],
  },
});

describe('fieldErrorsFrom', () => {
  it('maps backend 422 errors to form fields', () => {
    expect(fieldErrorsFrom(validation)).toEqual([
      { field: 'name', message: 'String should have at least 2 characters' },
      { field: 'speed_limit_kmh', message: 'must be positive' },
    ]);
  });

  it('ignores non-validation errors and foreign objects', () => {
    expect(fieldErrorsFrom(new ApiClientError({ status: 409, message: 'x', code: 'CONFLICT' }))).toEqual([]);
    expect(fieldErrorsFrom(new Error('boom'))).toEqual([]);
  });
});

describe('errorMessage', () => {
  it('prefers field errors, then the backend message, then the fallback', () => {
    expect(errorMessage(validation, 'fallback')).toBe(
      'name: String should have at least 2 characters; speed_limit_kmh: must be positive',
    );
    const conflict = new ApiClientError({ status: 409, message: 'Segment is already part of route.', code: 'CONFLICT' });
    expect(errorMessage(conflict, 'fallback')).toBe('Segment is already part of route.');
    expect(errorMessage(new ApiClientError({ status: 0, message: '', code: 'NETWORK_ERROR' }), 'fallback'))
      .toMatch(/Network error/);
    expect(errorMessage('weird', 'fallback')).toBe('fallback');
  });
});
