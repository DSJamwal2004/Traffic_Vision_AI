/**
 * Query-string building for GET /api/v1/alerts (AUDIT-018: filtering and
 * pagination are done by the server). Kept free of React so it is unit-testable.
 */
export type AlertStatusFilter = 'ACTIVE' | 'RESOLVED' | 'DISMISSED';

export interface AlertFilters {
  status?: AlertStatusFilter | '';
  severity?: string;
  alertType?: string;
  limit?: number;
}

/** Build the /alerts query string; filtering happens on the server (AUDIT-018). */
export function buildAlertsQuery(
  segmentId: string | null | undefined,
  filters: AlertFilters = {},
  skip?: number,
): string {
  const params = new URLSearchParams();
  if (segmentId) params.set('segment_id', segmentId);
  if (filters.status) params.set('status', filters.status);
  if (filters.severity) params.set('severity', filters.severity);
  if (filters.alertType) params.set('alert_type', filters.alertType);
  if (skip !== undefined && skip > 0) params.set('skip', String(skip));
  if (filters.limit !== undefined) params.set('limit', String(filters.limit));
  const query = params.toString();
  return query ? `/api/v1/alerts?${query}` : '/api/v1/alerts';
}
