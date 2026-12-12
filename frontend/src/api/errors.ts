/**
 * Helpers for reading backend errors from ApiClientError.
 *
 * The backend returns { detail, error_code, errors?: [{ field, message, type }] }
 * where `field` is a path such as "body -> name". Earlier forms read an
 * axios-style `err.response.data.detail[].loc/msg` shape that never exists with
 * our fetch client, so backend messages and field errors were never shown.
 */
import { ApiClientError } from './client';

export interface FieldError {
  field: string;
  message: string;
}

/** Field-level validation errors (422), keyed by the last path element. */
export function fieldErrorsFrom(error: unknown): FieldError[] {
  if (!(error instanceof ApiClientError) || error.status !== 422) return [];
  const errors = (error.detail as { errors?: unknown } | undefined)?.errors;
  if (!Array.isArray(errors)) return [];
  return errors
    .map((e) => {
      const path = typeof e?.field === 'string' ? e.field.split('->').map((p: string) => p.trim()) : [];
      const field = path[path.length - 1] ?? '';
      const message = typeof e?.message === 'string' ? e.message.replace(/^Value error, /, '') : '';
      return { field, message };
    })
    .filter((e) => e.field !== '' && e.field !== 'body' && e.message !== '');
}

/** A user-facing message for any failed request. */
export function errorMessage(error: unknown, fallback: string): string {
  if (error instanceof ApiClientError) {
    const fields = fieldErrorsFrom(error);
    if (fields.length > 0) return fields.map((f) => `${f.field}: ${f.message}`).join('; ');
    if (error.status === 0) return 'Network error. Check your connection and try again.';
    return error.message || fallback;
  }
  return fallback;
}
