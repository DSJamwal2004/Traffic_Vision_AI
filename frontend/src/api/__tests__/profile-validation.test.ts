import { describe, it, expect } from 'vitest';
import {
  utf8ByteLength,
  validateFullName,
  validateNewPassword,
  validatePasswordChange,
} from '../profile-validation';

describe('profile validation (AUDIT-020 / AUDIT-016)', () => {
  it('validates display names like the backend', () => {
    expect(validateFullName('  J ')).not.toBeNull();
    expect(validateFullName('Jo')).toBeNull();
    expect(validateFullName('x'.repeat(256))).not.toBeNull();
  });

  it('counts UTF-8 bytes, not characters', () => {
    expect(utf8ByteLength('abc')).toBe(3);
    expect(utf8ByteLength('é')).toBe(2);
    expect(utf8ByteLength('日本')).toBe(6);
  });

  it('enforces length, letter+digit and the 72-byte bcrypt limit', () => {
    expect(validateNewPassword('short1')).toMatch(/at least 8/);
    expect(validateNewPassword('lettersonly')).toMatch(/letter and one digit/);
    expect(validateNewPassword('12345678')).toMatch(/letter and one digit/);
    expect(validateNewPassword('a1' + 'b'.repeat(70))).toBeNull();          // exactly 72 bytes
    expect(validateNewPassword('a1' + 'b'.repeat(71))).toMatch(/72 bytes/); // 73 bytes
    expect(validateNewPassword('é1' + 'é'.repeat(36))).toMatch(/72 bytes/); // 38 chars, 76 bytes
    expect(validateNewPassword('Pässwört12')).toBeNull();                   // non-ASCII letters count as letters
  });

  it('requires the current password, a different new password and a matching confirmation', () => {
    expect(validatePasswordChange('', 'NewPass123', 'NewPass123')).toEqual({ currentPassword: expect.any(String) });
    expect(validatePasswordChange('OldPass123', 'OldPass123', 'OldPass123').newPassword).toMatch(/different/);
    expect(validatePasswordChange('OldPass123', 'NewPass123', 'NewPass124')).toEqual({ confirmPassword: 'Passwords do not match.' });
    expect(validatePasswordChange('OldPass123', 'NewPass123', 'NewPass123')).toEqual({});
  });
});
