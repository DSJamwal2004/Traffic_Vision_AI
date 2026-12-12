/**
 * Role checks mirroring the backend's require_role(...) guards, so the UI does
 * not issue requests that are guaranteed to be rejected (AUDIT-019).
 * The backend remains the authority; these only decide what to request/show.
 */
import type { UserRole } from './models';

/** Roles allowed on operator endpoints (insights, trends, reports, prediction analytics). */
export const OPERATOR_ROLES: readonly UserRole[] = ['ADMIN', 'TRAFFIC_CONTROLLER'];

export function isOperatorRole(role: UserRole | null | undefined): boolean {
  return role != null && OPERATOR_ROLES.includes(role);
}
