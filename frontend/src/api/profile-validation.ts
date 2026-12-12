/**
 * Client-side validation for the Profile page (AUDIT-020). Mirrors the backend
 * rules in schemas/user.py so users get immediate feedback; the server still
 * validates everything.
 */

/** bcrypt only uses the first 72 bytes of a password (AUDIT-016). */
export const MAX_PASSWORD_BYTES = 72;
export const MIN_PASSWORD_LENGTH = 8;

export function utf8ByteLength(value: string): number {
  return new TextEncoder().encode(value).length;
}

export function validateFullName(value: string): string | null {
  const trimmed = value.trim();
  if (trimmed.length < 2) return 'Name must be at least 2 characters.';
  if (trimmed.length > 255) return 'Name must be at most 255 characters.';
  return null;
}

export function validateNewPassword(value: string): string | null {
  if (value.length < MIN_PASSWORD_LENGTH) return `Password must be at least ${MIN_PASSWORD_LENGTH} characters.`;
  if (value.length > 128) return 'Password must be at most 128 characters.';
  if (utf8ByteLength(value) > MAX_PASSWORD_BYTES) {
    return 'Password is too long: at most 72 bytes (72 plain characters, fewer with accented or non-Latin characters).';
  }
  if (!/\p{L}/u.test(value) || !/\p{N}/u.test(value)) return 'Password must contain at least one letter and one digit.';
  return null;
}

export interface PasswordChangeErrors {
  currentPassword?: string;
  newPassword?: string;
  confirmPassword?: string;
}

export function validatePasswordChange(current: string, next: string, confirm: string): PasswordChangeErrors {
  const errors: PasswordChangeErrors = {};
  if (!current) errors.currentPassword = 'Enter your current password.';
  const nextError = validateNewPassword(next);
  if (nextError) errors.newPassword = nextError;
  else if (next === current) errors.newPassword = 'The new password must be different from the current one.';
  if (confirm !== next) errors.confirmPassword = 'Passwords do not match.';
  return errors;
}
