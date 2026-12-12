import { describe, it, expect } from 'vitest';
import { isOperatorRole, OPERATOR_ROLES } from '../roles';

describe('isOperatorRole (AUDIT-019)', () => {
  it('matches the backend require_role(TRAFFIC_CONTROLLER, ADMIN) guard', () => {
    expect([...OPERATOR_ROLES].sort()).toEqual(['ADMIN', 'TRAFFIC_CONTROLLER']);
    expect(isOperatorRole('ADMIN')).toBe(true);
    expect(isOperatorRole('TRAFFIC_CONTROLLER')).toBe(true);
  });

  it('rejects public users and unauthenticated sessions', () => {
    expect(isOperatorRole('PUBLIC_USER')).toBe(false);
    expect(isOperatorRole(null)).toBe(false);
    expect(isOperatorRole(undefined)).toBe(false);
  });
});
